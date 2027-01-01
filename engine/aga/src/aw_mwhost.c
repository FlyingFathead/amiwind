/* SPDX-License-Identifier: GPL-2.0-or-later
 * The game side of the compiled scripts (aw_mwvm.c): the file id1/mwscript.awm, the objects of the loaded map,
 * sounds, voices, music, the journal and the player (docs/MWSCRIPT_BYTECODE.md).
 *
 * On by default since v0.0.57 (aw_mwscript 1; dbg mwscript off switches it off, dbg mwscript tells what it does and
 * what was loaded): the file's resident part (scripts, code and the
 * tables they index) is read once when it is switched on, into one block that stays for the session; nothing is
 * allocated while scripts run. At each map change the objects that carry a script are attached: every edict whose
 * original reference (aw_ref) has a script in the file's bindings, and on an outdoor map every scripted placement
 * inside the map (sound markers and other activators the CHIM frames keep without an edict). The bindings are
 * read from disk at the map change and not kept.
 * Sounds play through Quake's mixer from the media catalogue's converted files (sound/pool/a<hash>.wav), voices
 * the same way on the speaker, music through the soundtrack player's own track numbers. */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_mwvm.h"
#include "aw_mwcode.h"
#include "aw_state.h"
#include "aw_world.h"
#include "aw_save.h"
#include "aw_hinged_door.h"
#include "aw_actors.h"
#include "aw_msgbox.h"
#include "aw_tryalloc.h"
#include "aw_actorstate.h"
#include "aw_character.h"
#include "aw_combat.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_animpick.h"
#include "aw_pcstanding.h"
#include "aw_effects.h"
#include "aw_soulgem.h"    /* ENCHANTING-61: the soul trap at a creature's death, Soultrap's invalid target */
#include "aw_spellstore.h"
#include "aw_cast.h"
#include "aw_bound.h"      /* AW_BoundActorWant, AW_BoundEffect: the other actors' bound items */
#include "aw_hand_models.h"
#include "aw_talk.h"
#include "aw_glut.h"
#include "aw_dial.h"
#include "aw_inventory.h"
#include "aw_move.h"
#include "aw_textdef.h"
#include "aw_ledger.h"
#include "aw_jhist.h"
#include "aw_maps.h"
#include "aw_rest.h"
#include "aw_crime.h"
#include "aw_levelup.h"
#include "aw_mappath.h"
#include "aw_npcpath.h"
#include "aw_ambient.h"   /* AW_AmbientLeaderOf: the fights' sides (COMBAT-ACTOR-VS-ACTOR-62) */   /* aw_path_fan: the followers' arrival spots (v0.0.62) */
#include "aw_story.h"     /* the player's control switches (v0.0.62, MWSCRIPT-PLAYER-CONTROL-62) */
#include "aw_activate.h"  /* AW_PERSON_HALF_X/Y, AW_PERSON_TOP: the hull a follower stands in where it arrives */
#include "aw_weather.h"   /* GetCurrentWeather (v0.0.62, MWSCRIPT-SMALL-FUNCTIONS-62) */
#include "aw_forced_rules.h"   /* the AWFS save block (v0.0.62, MWSCRIPT-GAP-FUNCTIONS-62) */
#include "aw_were_rules.h"     /* the change of form (v0.0.68, WEREWOLF-BODY-63) */
#include "aw_combat_were.h"    /* the claws' default multiplier (v0.0.68, NPC-WEREWOLF-FIGHTS-ARMED-68) */
#include "aw_view.h"           /* dbg werewolf: the look's sets by number */
#include "aw_detect.h"         /* Detect Animal's, Key's and Enchantment's marks (v0.0.72, NIGHT-EYE-DETECT-NO-EFFECT-71) */
extern int (*aw_worldui_detected)(float (*out)[3],unsigned char *kind,int max);   /* aw_worldui.c: the map draws them */
extern int (*aw_worldui_part)(int i,model_t **model,float *origin,float *angles);   /* aw_worldui.c: the plan, map_part */
extern void (*aw_cast_detect_report)(void);    /* aw_cast.c: "dbg cast spell list" prints the numbers and the marks */
extern void (*aw_cast_bound_report)(void);     /* aw_cast.c: and the other actors' bound items (MAGIC-BOUND-ITEMS-NOT-GIVEN-72) */
/* aw_actor_clip.c: an actor's collision top and own box at its scale, after a script's SetScale (CREATURE-SCALE-NOT-HELD-66;
 * declared where it is called, not through aw_actor_clip.h, which the CHIM world stages key) */
void AW_ActorClipSet(edict_t *e);
#include "aw_lava.h"           /* HurtStandingActor holds the lava volume's own damage back */
#include "aw_mwconsole.h"      /* the original's console commands (v0.0.63, MW-CONSOLE-COMMANDS-62) */
#include "aw_listbox.h"        /* the console target finder */
#include "aw_dbgspawn.h"       /* AW_SpawnMissWords: why a record is not spawned */
#include "aw_clock.h"          /* GetCurrentTime, the moons' phases (v0.0.63, MWSCRIPT-GAPS-63) */
#include "aw_sky.h"
#include "aw_mapfog.h"      /* the map's explored land (MAP-ORIGINAL-POI-66) */
#include <ctype.h>
#include "aw_roll.h"        /* the spell magnitude and resistance rolls (REST-CUT-TOO-OFTEN-67) */
#include "aw_water.h"       /* a room's water level (GETWATERLEVEL-COLUMN-NOT-ROOM-67, v0.0.68) */
#include "aw_drown.h"       /* NPCs drown (ACTOR-DROWNING-NOT-CARRIED-67, v0.0.68): the health path, the room's water */
#include "aw_objpose.h"     /* PlayGroup/LoopGroup on a placed object: its end pose (MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68) */
#include "aw_trackplay.h"   /* PlayGroup on an animated object of a CHIM room: its movers (ENDGAME-CHAMBER-COLLAPSE-63) */
#include "aw_questdbg.h"    /* dbg quest: the quests the scripts keep (DBG-QUEST-STAGES-69, v0.0.69) */
#include "aw_links.h"       /* AW_WaterWalkCastable: the Water Walking cast check (WATER-WALKING-DEEP-CAST-NOT-REFUSED-68) */
#include "aw_arealoop.h"    /* the area sounds: the scripts' 3D loops and the lights' own (SOUND-MARKERS-58, v0.0.70) */
#include "aw_weathersnd.h"  /* the weathers' sounds take their samples from the sound table (WEATHER-SOUNDS-MISSING-68) */
#include "aw_cstrip.h"      /* Companion Share: the strip's companion side (DIALOGUE-COMPANION-SHARE-MISSING-68, v0.0.70) */
#include "aw_dial_links.h"  /* the share's entry rule (AW_DialCompanionOffer) */
#include "aw_vanish.h"      /* dbg vanish: no greeting, no turn to the player, the health held (DBG-VANISH-72) */
#include "aw_events.h"      /* dbg events: the journal's and the known topics' lines (DBG-GAME-EVENT-LINES-73) */
#include "aw_spellmark.h"   /* the game's Mark and Recall as they land (MARK-RECALL-73) */
#include "aw_intervention.h"   /* Divine and Almsivi Intervention as they land (DIVINE-ALMSIVI-INTERVENTION-74) */
#include "aw_summon.h"      /* a summoned creature takes its summoner's foes (SUMMONED-CREATURES-62) */

#define FILE_NAME "mwscript.awm"
#define MAX_RESIDENT (1024*1024)
/* SOUND-MARKERS-58: 96 (was 32): a map's script sounds, its 3D loops among them (the busiest room loops 36 and an
 * outdoor cell 42: Molag Mar's canalworks, the lava fields); 52 bytes a slot, 4,992 bytes (was 1,536) */
#define LOOPS 96
#define SAYS 16
#define EDICT_REFS 1024
#define LOOP_ENTITY 30000          /* sound channels of placements without an edict (never a real edict) */
#define CHAN_SCRIPT 5
#define CHAN_SCRIPT_VOICE 2

/* MWSCRIPT-TICK-SHARE-66: the two fields this file reads on every edict (aw_ref, aw_source_id) found once per loaded
 * game code, not by name per edict (GetEdictFieldValue keeps only two names, and other files ask for others between
 * these calls); the same value as GetEdictFieldValue gives, NULL when the game code has no such field */
ddef_t *ED_FindField(char *name);   /* pr_edict.c */
static eval_t *field_of(edict_t *e,int which){
    static const char *names[2]={"aw_ref","aw_source_id"};
    static const void *loaded[2];static int ofs[2];
    if(!e || !progs)return NULL;
    if(loaded[which]!=(const void *)pr_fielddefs){
        ddef_t *d=ED_FindField((char *)names[which]);
        ofs[which]=d?(int)d->ofs:-1;loaded[which]=(const void *)pr_fielddefs;
    }
    return ofs[which]<0?NULL:(eval_t *)((char *)&e->v+ofs[which]*4);
}
#define field_ref(e) field_of((e),0)
#define field_source(e) field_of((e),1)

static cvar_t mwscript={"aw_mwscript","1",true};
/* MAGIC-ACTIVE-EFFECTS-CAP-32-75 (dbg effects bound): 1 = each pass over the active effects ends at the last one in use,
 * 0 = it looks at all of the pool's places; the same effects either way */
static cvar_t aw_fx_bound={"aw_fx_bound","1",true};
void AW_EffectsBounded(int on);   /* aw_effects.c */
static unsigned char *resident;static unsigned long resident_bytes,file_bytes;
static const char *load_why="not read yet";   /* the console answer (dbg mwscript): why the file is not loaded */
static int load_failed,attached_map;
static char map_name[64];static void *map_model,*script_model;   /* the map the objects / the scripts attached to */
static unsigned long server_spawns;   /* AW_MwscriptServerReset: each one attaches the map again (the same map's too) */
static char *topic_names;static int *topic_offsets;static int32_t *topic_values;
/* ambience: the loop is a dungeon ambience (the sound table's flag 2, tools/mwscript/awms.py AMBIENCE_SOUNDS): while one
 * plays the exploration music rests (TOMB-MUSIC-OVER-AMBIENT-60, aw_music.c AW_MusicAmbience) */
/* area: the loop is an area source (aw_arealoop.h, key AW_AREALOOP_SCRIPT(slot)), not a sound on an entity channel */
typedef struct {int used,instance,looping,sound,channel,entity,ambience,area;float until,volume;vec3_t origin;} loop_t;
static loop_t loops[LOOPS];
static void loop_stop(int i){
    if(loops[i].area)AW_AreaLoopStop(AW_AREALOOP_SCRIPT(i));
    else S_StopSound(loops[i].entity,loops[i].channel);
    loops[i].used=0;loops[i].area=0;
}
static int area_settle_pending;   /* the map's first script tick has run: AW_AreaLoopSettle (attach_map) */
typedef struct {int entity;float until;} say_t;
static say_t says[SAYS];
static struct {uint32_t ref;int entity;} edict_refs[EDICT_REFS];static int edict_ref_count;
static unsigned long attach_edicts,attach_places,attach_rooms,attach_refused,bindings_read;

/* --- strings from the file on disk (only for logging and the journal names) --- */
static int read_string_from(FILE *f,long base,int index,char *out,int capacity){
    uint32_t offset,rows,bytes;unsigned char b[4];int n=0,c;
    out[0]=0;
    if(index<0 || !AW_MwvmSection("STRS",&offset,&rows,&bytes) || (uint32_t)index>=rows)return 0;
    if(fseek(f,base+(long)offset+4L*index,SEEK_SET) || fread(b,1,4,f)!=4)return 0;
    if(fseek(f,base+(long)offset+4L*rows+(long)(((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|b[3]),
             SEEK_SET))return 0;
    while(n<capacity-1 && (c=fgetc(f))!=EOF && c)out[n++]=(char)c;
    out[n]=0;return n;
}
/* DIALOGUE-CLOSE-FRAME-FREEZE-59: every read_string opened the file (a directory walk and a 16 KB buffer fill on
 * the Amiga file system, tens of ms in the emulator). A conversation's greeting tests SameRace/SameSex on every
 * candidate INFO (speaker_pair) and the disposition reads the speaker's race, so opening a talk with Fargoth read
 * the same race name hundreds of times and the game stood still for about 14 s. The file's strings never change
 * while it is loaded: the short ones are kept here (STR_CACHE x 64 bytes, round robin), so a name costs one disk
 * read per session. string_reads counts the disk reads (dbg and the dialogue's open-time line). */
#define STR_CACHE 64
static struct {int index;short length;char text[64];} str_cache[STR_CACHE];static int str_cache_next,str_cache_ready;
static unsigned long string_reads;
unsigned long AW_MwscriptStringReads(void){return string_reads;}
/* SAVE-INSIDE-SCRIPT-STEP-66 (aw_save.h aw_save_busy): above 0 while the frame's script tick or a dialogue answer's
 * result script runs; a save asked for in there (a console command a script's message box lets through, the save
 * menu) is queued and written by AW_SaveTick at the next settled frame */
static int script_depth;
static int save_busy(void){return script_depth>0;}
/* SAVE-AUTOSAVE-REGRESSED-67 (aw_save.h aw_save_busy_clear): a depth an error left behind set back to 0; the save tick
 * asks for it, since it runs at the frame level where no script step can be running */
static void save_busy_clear(void){script_depth=0;}
/* ARRIVAL-LONG-FRAME-DEV6-59: the file is opened once and kept open while it is loaded (one handle), never once per
 * string read (five opens, about 1 s, in the arrival frame); closed when the scripts load again */
static FILE *str_file;static long str_base;
/* FILE-LOOKUPS-FEWER-SHORTER-79: the stream buffer of the two handles that read single rows of the file (the strings here,
 * the actors' tables in AW_MwscriptActors): a row, its name and its items lie in different tables, so nearly every read is
 * of another place and fills the buffer again. Whole sectors go past the file system's own buffers, so with 1 KB every one of
 * these was a disk command: about 16,900 of the 80,800 of five loads, for 1,060 different KB. Less than a sector comes out of
 * the partition's buffers, which hold what is asked in turns. 128 bytes hold the longest row (98 bytes) and all but 109 of
 * the 25,712 strings; replayed on those loads they make fewer disk commands than 256 and no more calls than 1 KB did
 * (docs/STORAGE.md). The result scripts' handle reads runs in order and keeps its 1 KB. */
#define ROW_BUFFER 128
static void mw_target(void);       /* the console target finder (MW-CONSOLE-COMMANDS-62), below */
static void results_close(void);   /* the result scripts' handle (MWSCRIPT-RESULT-LONG-FRAME-62), closed at a load */
static void string_cache_clear(void){int i;for(i=0;i<STR_CACHE;i++)str_cache[i].index=-1;str_cache_next=0;str_cache_ready=1;
    if(str_file){fclose(str_file);str_file=NULL;}}
static int read_string(int index,char *out,int capacity){
    FILE *f=NULL;int n=0,i;
    out[0]=0;
    if(capacity<1)return 0;
    if(!str_cache_ready)string_cache_clear();
    for(i=0;i<STR_CACHE;i++)if(str_cache[i].index==index && index>=0){
        n=str_cache[i].length<capacity-1?str_cache[i].length:capacity-1;
        memcpy(out,str_cache[i].text,(size_t)n);out[n]=0;return n;
    }
    if(!str_file){
        extern int com_fopen_buffer;int got;
        com_fopen_buffer=ROW_BUFFER;got=COM_FOpenFile(FILE_NAME,&f);com_fopen_buffer=0;   /* small random reads */
        if(got<=0 || !f){if(f)fclose(f);return 0;}
        str_file=f;str_base=ftell(f);
    }
    string_reads++;
    n=read_string_from(str_file,str_base,index,out,capacity);
    if(n>0 && n<(int)sizeof(str_cache[0].text) && n<capacity-1){   /* the whole string (not cut by CAPACITY) is kept */
        i=str_cache_next;str_cache_next=(str_cache_next+1)%STR_CACHE;
        str_cache[i].index=index;str_cache[i].length=(short)n;memcpy(str_cache[i].text,out,(size_t)n+1);
    }
    return n;
}
/* The globals' names for the text defines (aw_textdef.c, BOOK-TEXT-MACROS-58), read ONCE and kept (32 bytes per
 * global, at most 512 globals: 16 KB at most). DIALOGUE-OPEN-STALL-58: the first version opened the compiled
 * scripts' file and seeked to every global's name for every define it did not know, so one conversation line could
 * cost thousands of disk seeks on an Amiga file system and the game stood still for many seconds when a
 * conversation opened. The one load reads two runs of the file in one read each (the string offsets of the globals'
 * names, then the strings between the first and the last of them, 256 KB at most, freed at once): a storm of single
 * seeks also met the emulator's disk stall (CHIM-SEYDA-BALMORA-LOAD-HANG-43). NAMES: NUL-separated; OFFSETS[g] the
 * start of global G's name, -1 none. */
#define GLOBAL_NAMES_RUN (256L*1024L)
static char *global_names;static short *global_offsets;static int global_count=-1;
static uint32_t rd_be32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static void global_names_load(void){
    FILE *f=NULL;long base;int g,count=AW_MwvmGlobalCount(),index,n,used=0,lo=-1,hi=-1;
    uint32_t offset,rows,bytes,first=0,last=0,at;unsigned char *table=NULL,*text=NULL;long span;
    if(global_count==count)return;
    free(global_names);free(global_offsets);global_names=NULL;global_offsets=NULL;global_count=count;
    if(count<=0)return;
    if(!(global_offsets=(short *)AW_TryMalloc(sizeof(short)*(size_t)count)) ||
       !(global_names=(char *)AW_TryMalloc((size_t)count*32))){
        free(global_offsets);global_offsets=NULL;global_count=0;return;
    }
    for(g=0;g<count;g++){
        global_offsets[g]=-1;
        if((index=AW_MwvmGlobalName(g,NULL))<0)continue;
        if(lo<0 || index<lo)lo=index;
        if(index>hi)hi=index;
    }
    if(lo<0 || !AW_MwvmSection("STRS",&offset,&rows,&bytes) || (uint32_t)hi>=rows)return;
    if(COM_FOpenFile(FILE_NAME,&f)<=0 || !f){if(f)fclose(f);return;}
    base=ftell(f);
    span=4L*(hi-lo+1);   /* 1: the offsets of the globals' names, one read */
    if(span<=GLOBAL_NAMES_RUN && (table=(unsigned char *)AW_TryMalloc((size_t)span))!=NULL &&
       !fseek(f,base+(long)offset+4L*lo,SEEK_SET) && fread(table,1,(size_t)span,f)==(size_t)span){
        int seen=0;
        for(g=0;g<count;g++){
            if((index=AW_MwvmGlobalName(g,NULL))<0)continue;
            at=rd_be32(table+4*(index-lo));
            if(!seen){first=last=at;seen=1;}
            if(at<first)first=at;
            if(at>last)last=at;
        }
        span=(long)(last-first)+64;   /* 2: the strings from the first name to the end of the last, one read */
        if(span<=GLOBAL_NAMES_RUN && (text=(unsigned char *)AW_TryMalloc((size_t)span+1))!=NULL &&
           !fseek(f,base+(long)offset+4L*rows+(long)first,SEEK_SET)){
            span=(long)fread(text,1,(size_t)span,f);text[span]=0;
            for(g=0;g<count;g++){   /* a name over 31 characters is never a define */
                const char *name;
                if((index=AW_MwvmGlobalName(g,NULL))<0)continue;
                at=rd_be32(table+4*(index-lo))-first;
                if((long)at>=span)continue;
                name=(const char *)text+at;
                for(n=0;(long)at+n<span && name[n];n++);
                if(n<=0 || n>31 || (long)at+n>=span || used+n+1>count*32)continue;
                global_offsets[g]=(short)used;memcpy(global_names+used,name,(size_t)n);global_names[used+n]=0;used+=n+1;
            }
        }
    }
    free(table);free(text);
    fclose(f);
}
int AW_MwscriptGlobalPrefix(const char *text,int run,int *length){
    int g,n,k,best=-1;const char *name;
    *length=0;
    if(run<=0)return -1;
    global_names_load();
    if(!global_names || !global_offsets)return -1;
    for(g=0;g<global_count;g++){
        if(global_offsets[g]<0)continue;
        name=global_names+global_offsets[g];n=(int)strlen(name);
        if(n<=*length || n>run)continue;
        for(k=0;k<n && (name[k]|((name[k]>='A' && name[k]<='Z')?32:0))==(text[k]|((text[k]>='A' && text[k]<='Z')?32:0));k++);
        if(k==n){best=g;*length=n;}
    }
    return best;
}
int AW_MwscriptGlobalType(int global){int type=-1;return AW_MwvmGlobalName(global,&type)<0?-1:type;}
/* Item ids the player's inventory queries name: kept after the first read (a script asks every frame). */
#define ID_CACHE 16
static struct {int index;char id[64];} id_cache[ID_CACHE];static int id_cache_next;
static const char *cached_id(int index){
    int i;
    for(i=0;i<ID_CACHE;i++)if(id_cache[i].id[0] && id_cache[i].index==index)return id_cache[i].id;
    i=id_cache_next;id_cache_next=(id_cache_next+1)%ID_CACHE;
    id_cache[i].index=index;
    if(!read_string(index,id_cache[i].id,sizeof(id_cache[i].id)))return NULL;
    return id_cache[i].id;
}

/* --- the host table --- */
static edict_t *edict_of(int number){return number>0 && number<sv.num_edicts?EDICT_NUM(number):NULL;}
static int entity_of_reference(uint32_t ref){
    int low=0,high=edict_ref_count-1;
    while(low<=high){
        int mid=(low+high)/2;
        if(edict_refs[mid].ref<ref)low=mid+1;else if(edict_refs[mid].ref>ref)high=mid-1;else return edict_refs[mid].entity;
    }
    return -1;
}
/* Where a target is: an edict number (0: none) and a position. */
static int locate(int instance,int target,vec3_t at){
    aw_mwvm_instance_t *in=AW_MwvmInstance(instance);edict_t *e;int number;
    if(target==AW_MWVM_PLAYER){
        if(!sv_player)return -1;
        VectorCopy(sv_player->v.origin,at);return NUM_FOR_EDICT(sv_player);
    }
    if(target==AW_MWVM_SELF){
        if(!in)return -1;
        VectorCopy(in->origin,at);return in->entity>0?in->entity:0;
    }
    number=entity_of_reference(AW_MwvmObjectReference(target));
    e=edict_of(number);if(!e)return -1;
    VectorCopy(e->v.origin,at);return number;
}
static sfx_t *pool_sound(const unsigned char hash[8]){
    char name[32];int i;
    strcpy(name,"pool/a");
    for(i=0;i<8;i++)sprintf(name+6+2*i,"%02x",hash[i]);
    strcpy(name+22,".wav");
    return S_PrecacheSound(name);
}
/* WEATHER-SOUNDS-MISSING-68 (aw_weathersnd.h): the sample of the SNDS row SOUND and its record's volume through OpenMW's
 * curve (the weather plays its sounds with no place at the record's volume); NULL without a converted file */
sfx_t *AW_MwscriptSoundSfx(int sound,float *level){
    unsigned char hash[8];int centis,vol,near_units,far_units;sfx_t *s;
    if(level)*level=0;
    if(!AW_MwvmSound(sound,hash,&centis,&vol,&near_units,&far_units) || !(s=pool_sound(hash)))return NULL;
    if(level)*level=AW_AreaLoopRecordVolume(vol);
    return s;
}
/* PlaySound, PlaySoundVP, PlaySound3D(VP), PlayLoopSound3D(VP), StopSound and GetSoundPlaying (rules from OpenMW
 * apps/openmw/mwscript/soundextensions.cpp: the 2D forms on the listener, the 3D forms on the reference, a loop
 * until StopSound; GetSoundPlaying asks about that reference's sound) */
/* SOUND-MARKERS-58: the reference a loop is silent with while it is disabled or taken (the script's own object, or the
 * object it names); 0: none (the player, a held item's key) */
static unsigned loop_reference(int instance,int target){
    aw_mwvm_instance_t *in;uint32_t ref;
    if(target==AW_MWVM_PLAYER)return 0;
    if(target==AW_MWVM_SELF){in=AW_MwvmInstance(instance);ref=in?in->reference:0;}
    else ref=AW_MwvmObjectReference(target);
    return ref>0 && ref<=0xFFFFFFu?(unsigned)ref:0;
}
/* MWSCRIPT-SOUND-NO-ENTITY-72: the script sounds started, those at a placement without an entity, and those not played
 * (aw_mwscript_status); the transforms' reference (below) and a placement adopted as a mover (aw_hinged_door.c) */
static unsigned long sounds_played,sounds_placed,sounds_missed;
static unsigned long wolf_sounds_asked,wolf_sounds_played;   /* the werewolf's (WEREWOLF-PLAYER-NO-ATTACK-73) */
static void wolf_run_tick(int want);static int wolf_sound(const char *prefix);   /* below, with the other Wolf sounds */
static uint32_t transform_reference(int instance,int target);
int AW_MoverAdopt(unsigned reference,const float *near);
static void host_sound(int instance,int target,int sound,int how,float gain,float pitch){
    unsigned char hash[8];int centis,vol,near_units,far_units,entity,i,slot=-1,placed=0;vec3_t at;sfx_t *s;float attenuation;
    (void)pitch;   /* Quake's mixer has no pitch; the VP forms keep their volume */
    entity=locate(instance,target,at);
    if(how==AW_MWSND_STOP){
        for(i=0;i<LOOPS;i++)if(loops[i].used && loops[i].instance==instance && loops[i].sound==sound)loop_stop(i);
        return;
    }
    /* MWSCRIPT-SOUND-NO-ENTITY-72 (OpenMW 0.53 mwscript/soundextensions.cpp OpPlaySound3D: playSound3D on the reference,
     * any reference, at its place): a named object with no entity of its own (a scripted mover, a room's scenery: the
     * two spherical doors Dagoth Ur's first form opens with "Door Stone Open") sounds where its placement stands now, as
     * GetPos finds it (host_position); before, its sound was dropped here. Only an object that is nowhere is missed. */
    if(entity<0 && target!=AW_MWVM_PLAYER && target!=AW_MWVM_SELF){
        uint32_t ref=transform_reference(instance,target);
        if(ref && (AW_MoverOrigin(ref,at) || (AW_MoverAdopt(ref,NULL) && AW_MoverOrigin(ref,at)))){entity=0;placed=1;}
    }
    if(entity<0 || !AW_MwvmSound(sound,hash,&centis,&vol,&near_units,&far_units)){sounds_missed++;return;}
    if(!(s=pool_sound(hash))){sounds_missed++;return;}
    if(how==AW_MWSND_LOOP){
        /* SOUND-MARKERS-58 (OpenMW 0.53 mwscript/soundextensions.cpp OpPlayLoopSound3D: playSound3D on the reference with
         * PlayMode::Loop until StopSound): the loop is an area source (aw_arealoop.h) with the record's volume through
         * OpenMW's curve and its hearing distances (game units, 4 to an engine unit): looped by the mixer itself and
         * mixed only while it is among the loudest at the player, never on the eight entity channels, so it never
         * cuts a voice, a footstep or a door. It stays at the object it started on (the restart at the script's own
         * object is gone: MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68) and goes silent while that object is disabled or taken. */
        for(i=0;i<LOOPS;i++){
            if(loops[i].used && loops[i].instance==instance && loops[i].sound==sound){
                if(loops[i].area && AW_AreaLoopPlaying(AW_AREALOOP_SCRIPT(i)))return;   /* already looping */
                slot=i;break;
            }
            if(!loops[i].used && slot<0)slot=i;
        }
        if(slot<0){sounds_missed++;return;}
        if(loops[slot].used && !loops[slot].area)S_StopSound(loops[slot].entity,loops[slot].channel);
        gain=gain<0?0:gain>1?1:gain;
        loops[slot].used=1;loops[slot].instance=instance;loops[slot].sound=sound;loops[slot].area=1;
        loops[slot].entity=entity>0?entity:LOOP_ENTITY+slot;loops[slot].channel=CHAN_SCRIPT;
        loops[slot].until=1.0e30f;VectorCopy(at,loops[slot].origin);   /* GetSoundPlaying: 1 until it is stopped */
        loops[slot].looping=1;loops[slot].volume=gain;
        loops[slot].ambience=AW_MwvmSoundAmbience(sound);
        if(!AW_AreaLoopStart(AW_AREALOOP_SCRIPT(slot),s,at,gain*AW_AreaLoopRecordVolume(vol),near_units*0.25f,
                             far_units*0.25f,loop_reference(instance,target))){loops[slot].area=0;sounds_missed++;}
        else{sounds_played++;if(placed)sounds_placed++;}
        return;
    }
    gain*=vol/255.0f;
    if(gain>1)gain=1;
    if(gain<0)gain=0;
    /* Quake's mixer fades linearly to silence at 1000/attenuation engine units; the record's far distance is
     * in game units (4 per engine unit). The 2D form plays on the listener at full volume. */
    attenuation=how==AW_MWSND_2D || far_units<=0?0:1000.0f/((float)far_units*0.25f);
    if(how==AW_MWSND_2D){entity=cl.viewentity;VectorCopy(r_origin,at);}
    for(i=0;i<LOOPS;i++){
        if(loops[i].used && loops[i].instance==instance && loops[i].sound==sound){slot=i;break;}
        if(!loops[i].used && slot<0)slot=i;
    }
    if(slot<0){sounds_missed++;return;}
    /* one copy of a sound on an object (OpenMW SoundManager::playSound3D stops the previous one): a loop of it ends */
    if(loops[slot].used && loops[slot].area){AW_AreaLoopStop(AW_AREALOOP_SCRIPT(slot));loops[slot].area=0;}
    loops[slot].used=1;loops[slot].instance=instance;loops[slot].sound=sound;
    loops[slot].entity=entity>0?entity:LOOP_ENTITY+slot;loops[slot].channel=CHAN_SCRIPT;
    loops[slot].until=(float)realtime+(centis>0?centis/100.0f:0.5f);VectorCopy(at,loops[slot].origin);
    loops[slot].looping=0;loops[slot].volume=gain*255.0f/(vol>0?vol:255);
    loops[slot].ambience=0;
    S_StartSound(loops[slot].entity,CHAN_SCRIPT,s,at,gain,attenuation);
    sounds_played++;if(placed)sounds_placed++;
}
/* ENDGAME-CHAMBER-COLLAPSE-63: an animated object's sound key (aw_trackplay.c): the SOUN record ID played once at AT, as
 * OpenMW's handleTextKey plays a 'sound: ID' key (playSound3D at the object, volume 1: the record's volume and its far
 * distance). The row is found by its name among the script stage's sound rows (tools/prepare_mwscript.py interns the
 * object movers' keys, config/object-movers.json). KEY: the object's own channel key, past every edict, the loops' and
 * the speakers' keys. 1 played, 0 no row or no sample. */
#define TRACK_SOUND_ENTITY 0x70000
int AW_MwscriptSoundAt(const char *id,const float *at,int key){
    unsigned char hash[8];int centis,vol,near_units,far_units,k,n=AW_MwvmSoundCount();char name[64];sfx_t *s;
    float gain,attenuation;vec3_t where;
    if(!id || !*id || !at)return 0;
    for(k=0;k<n;k++)
        if(read_string(AW_MwvmSoundName(k),name,sizeof(name)) && !Q_strcasecmp(name,(char *)id))break;
    if(k==n || !AW_MwvmSound(k,hash,&centis,&vol,&near_units,&far_units) || !(s=pool_sound(hash)))return 0;
    (void)centis;(void)near_units;
    gain=vol/255.0f;
    if(gain>1)gain=1;
    attenuation=far_units<=0?0:1000.0f/((float)far_units*0.25f);
    VectorCopy(at,where);
    S_StartSound(TRACK_SOUND_ENTITY+(key&0xFF),CHAN_SCRIPT,s,where,gain,attenuation);
    return 1;
}
static int host_sound_playing(int instance,int target,int sound){
    int i;(void)target;
    for(i=0;i<LOOPS;i++)if(loops[i].used && loops[i].instance==instance && loops[i].sound==sound &&
                           realtime<loops[i].until)return 1;
    return 0;
}
/* Say (rule from OpenMW apps/openmw/mwscript/soundextensions.cpp OpSay: the voice file on the actor through the
 * sound manager's say, its text shown only as a subtitle; SayDone: OpSayDone, the actor's say finished). The
 * dialogue's own voice lines (greetings, combat taunts, hit and flee lines) go through
 * apps/openmw/mwdialogue/dialoguemanagerimp.cpp DialogueManager::say instead, which also refuses an actor that is
 * already speaking, an NPC under water and a knocked-down actor: the greeting and combat tables carry that rule
 * (docs/NPC_VOICE_TABLE.md), not a script's Say. */
/* SCRIPTED-EVENTS-FALLING-MAGE-62: the session's Say calls, started and not (no actor in the world, no voice row, no
 * sample in the pool), and the entity and length of the last one started (aw_mwscript_status) */
static unsigned long says_started,says_missed,says_placed;static int say_last_entity;static float say_last_seconds;
/* SAY-NO-ENTITY-SILENT-70: the sound key of a speaker with no entity of its own (an object the world draws without an
 * edict: a load door outdoors or in a room, a room's scenery; locate gives 0 for it): SAY_ENTITY + its instance, past
 * every edict and the loops' keys, so its voice has a channel of its own and SayDone a key to ask */
#define SAY_ENTITY (LOOP_ENTITY+LOOPS)
static int say_speaker(int instance,int entity){return entity>0?entity:SAY_ENTITY+instance;}
/* NPC-CONVERSATION-FACING-23 (the maintainer's rule, 4 December 2026: a speaker who talks to the player faces him while
 * it talks): a speaker that stands turns toward the player while its line plays, by the greeting's own turn (world.qc
 * aw_npc_idle turns an NPC to the player while aw_face_until lies ahead, and aw_ambient.c holds a wandering package for
 * that time, as OpenMW 0.51 actors.cpp turnActorToFacePlayer stops the actor while it turns): the line's time is its
 * greeting time. A speaker that walks keeps its walk (aw_moving); the opening's own speakers (aw_intro_role, which
 * aw_npc_idle leaves alone) turn in aw_intro.c. */
static void say_face(edict_t *e,double seconds){
    eval_t *until=GetEdictFieldValue(e,"aw_face_until"),*moving=GetEdictFieldValue(e,"aw_moving");
    if(!until || e==sv_player || (moving && moving->_float))return;
    if(AW_Vanished(sv_player))return;   /* DBG-VANISH-72: no one turns to the vanished player */
    if(until->_float<sv.time+seconds)until->_float=(float)(sv.time+seconds);
}
static void host_say(int instance,int target,int voice,int text){
    unsigned char hash[8];int centis=0,entity,i,slot=0,voiced,row,speaker;vec3_t at;sfx_t *s=NULL;char line[256];double seconds;
    entity=locate(instance,target,at);
    /* SAY-NO-ENTITY-SILENT-70 (OpenMW 0.53 mwscript/soundextensions.cpp OpSay: SoundManager::say on the reference, any
     * reference, at its place, and its text): an object with no entity of its own speaks at its instance's place (the
     * Cavern of the Incarnate's door: "The star is the key.", the dawn line; the riddle door of Hrothmund's Barrow);
     * before, its Say was dropped here, voice and line. Only an object that is nowhere (-1) is missed. */
    if(entity<0){says_missed++;return;}
    speaker=say_speaker(instance,entity);
    if(!entity)says_placed++;
    row=AW_MwvmVoice(voice,hash,&centis);
    voiced=row && (s=pool_sound(hash))!=NULL;
    line[0]=0;
    if(text>=0 && !read_string(text,line,sizeof(line)))line[0]=0;
    seconds=row && centis>0?centis/100.0:AW_MsgBoxSeconds(line);
    /* OPENING-REGRESSION-64: the Say's own text in the speech box (OpenMW soundextensions.cpp OpSay shows the text
     * with subtitles on, ours always): the clerk's and the dock guard's lines were voice only, nothing to read on a
     * machine without sound. A speaker with no entity has no name to show (OpenMW shows the text alone). */
    if(line[0]){
        const char *who="";
        if(entity>0){edict_t *e=EDICT_NUM(entity);who=e->v.netname?pr_strings+e->v.netname:"";}
        AW_UIVoiceSubtitle(who,line,seconds);
    }
    if(voiced){S_StartSound(speaker,CHAN_SCRIPT_VOICE,s,at,1.0f,1.0f);says_started++;}
    else says_missed++;
    /* SayDone keeps the original's pacing without a sample too: the line's time is recorded either way */
    if(!voiced && !line[0])return;
    if(entity>0)say_face(EDICT_NUM(entity),seconds);   /* NPC-CONVERSATION-FACING-23 */
    say_last_entity=speaker;say_last_seconds=(float)seconds;
    for(i=0;i<SAYS;i++){if(says[i].entity==speaker){slot=i;break;}if(says[i].until<says[slot].until)slot=i;}
    says[slot].entity=speaker;says[slot].until=(float)(realtime+seconds);
}
static int host_say_done(int instance,int target){
    int entity,i,speaker;vec3_t at;
    entity=locate(instance,target,at);
    if(entity<0)return 1;
    speaker=say_speaker(instance,entity);   /* SAY-NO-ENTITY-SILENT-70: a speaker with no entity is asked by its key */
    for(i=0;i<SAYS;i++)if(says[i].entity==speaker && realtime<says[i].until)return 0;
    return 1;
}
static void host_music(int music){int track=AW_MwvmMusic(music);if(track>=0)AW_MusicScriptTrack(track);}
/* GetDistance (OpenMW 0.51 apps/openmw/mwscript/miscextensions.cpp OpGetDistance: the 3D distance between the script's
 * own reference and the target, in game units). SCRIPTED-EVENT-PAST-DRAW-DISTANCE-62: the earlier rule that fired a
 * far event just inside the draw distance is withdrawn (decided for the project 7 November 2026): the falling mage's
 * fallingScript runs on his journal on the ground and fires at the original's 2000 units from it, as the original. The
 * SCRP row's far trigger field stays in the file (awms.py) but is no longer read here. */
static float host_distance(int instance,int target){
    vec3_t a,b,d;
    if(locate(instance,AW_MWVM_SELF,a)<0 || locate(instance,target,b)<0)return 1.0e9f;
    VectorSubtract(a,b,d);
    return (float)Length(d)*4.0f;   /* game units */
}
static int host_menu_mode(void){return key_dest!=key_game || AW_ModalWorldFrozen();}
static int32_t host_query(int instance,int query,int operand){
    const char *id;(void)instance;
    if(query==AWQ_ITEM_COUNT && (id=cached_id(operand))!=NULL)return AW_StateGet(&aw_state,AW_ITEM,id);
    return 0;   /* the other queries are not available yet (the compiler marks such scripts VOLATILE) */
}
/* the journal-updated notice (aw_dialwin.c sets it at start: the game's sJournalEntry; none in the native tests) */
void (*aw_journal_updated)(void);static int32_t host_journal_get(int topic){
    int32_t story;
    if(topic<0 || topic>=AW_MwvmTopicCount() || !topic_values)return 0;
    story=AW_StateGet(&aw_state,AW_JOURNAL,topic_names+topic_offsets[topic]);
    return story>topic_values[topic]?story:topic_values[topic];
}
/* DBG-GAME-EVENT-LINES-73 (aw_events.h): dbg events binds these while it is on; NULL: off (and the native tests) */
void (*aw_event_journal)(const char *quest,int32_t index,int32_t was,int how);
void (*aw_event_topic)(int row);
static void host_journal_set(int topic,int32_t index,int advance){
    const char *name;
    if(topic<0 || topic>=AW_MwvmTopicCount() || !topic_values)return;
    name=topic_names+topic_offsets[topic];
    if(advance){
        /* JOURNAL-LOWER-INDEX-ENTRY-64 (aw_jhist.h AW_JHistJournal): an entry at or below the kept index is still
         * dated once when the table has it, so its finished or restart mark counts; the kept index only rises */
        int32_t current=host_journal_get(topic);int r;
        int32_t days=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days"),ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
        if(!AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ready"))ms=32400000;
        /* the journal table's answer for the stage, above the kept index too (JOURNAL-NO-ROW-NOTICE-76); none known
         * (the native tests): a rising index has its row */
        r=AW_JHistJournal(&aw_jhist,AW_LedgerNameHash(name),current,index,
                          aw_journal_entry_exists?aw_journal_entry_exists(name,index):index<=current?0:1,days,ms);
        if((r&AW_JH_RAISE) && !(r&(AW_JH_NOTICE|AW_JH_SILENT))){
            /* a stage with no row: the index alone, as SetJournalIndex sets it (no dated entry, no notice); a row with
             * an empty text (AW_JH_SILENT, JOURNAL-NOTICE-EMPTY-ENTRY-67) is dated and raised below, without the notice */
            topic_values[topic]=index;AW_StateSet(&aw_state,AW_JOURNAL,name,index);
            if(aw_event_journal)aw_event_journal(name,index,current,1);   /* dbg events: "Journal index set" */
            return;
        }
        if(r&AW_JH_RAISE){topic_values[topic]=index;AW_JournalAdd(&aw_state,name,index);}   /* the 32-slot copy, for older readers */
        if((r&AW_JH_NOTICE) && aw_journal_updated)aw_journal_updated();   /* "Your journal has been updated." */
        if((r&AW_JH_NOTICE) && aw_event_journal)aw_event_journal(name,index,current,0);   /* dbg events, beside it */
        if((r&AW_JH_SILENT) && aw_event_journal)aw_event_journal(name,index,current,1);   /* an empty entry: no page */
    }else{
        int32_t was=aw_event_journal?host_journal_get(topic):0;
        topic_values[topic]=index;AW_StateSet(&aw_state,AW_JOURNAL,name,index);
        if(aw_event_journal && was!=index)aw_event_journal(name,index,was,1);   /* SetJournalIndex: dbg events */
    }
}
static void host_notyet(int name,int script){
    char what[48],where[48];
    read_string(name,what,sizeof(what));read_string(script,where,sizeof(where));
    Con_DPrintf("MWScript: %s is not carried out yet (first in %s); logged once.\n",what,where);
}
static void host_warn(const char *what,int script){
    char where[48];
    if(script>=0)read_string(script,where,sizeof(where));else strcpy(where,"-");
    Con_Printf("MWScript: %s (%s).\n",what,where);
}
/* EXPANSION-SCRIPT-LIMITS-66: a table the build planned from the game (tools/mwscript/plan.py, the file's CONF) is
 * full. While the map's objects are attached (attach_map) the plan itself was wrong: a clear stop with the numbers,
 * never a map whose scripts silently do not run (MWVM-INSTANCES-256-66). Outside it (a console's StartScript, a
 * script-made copy past the allowance) the one action is refused with the numbers in the console. */
static int attaching;
static void host_full(const char *table,int planned,int used){
    if(attaching)
        Sys_Error("MWScript: the build planned %d %s and this map needs more (%d in use): the compiled scripts' plan is "
                  "wrong; rebuild the scripts (tools/mwscript/plan.py)",planned,table,used);
    Con_Printf("MWScript: refused: the build planned %d %s, %d in use.\n",planned,table,used);
}
/* --- object state (v0.0.51): Disable/Enable and Lock/Unlock by the placement's reference, kept in saved games
 * (aw_save.h AW_CHANGE_DISABLED, AW_CHANGE_LOCK). A disabled placement with an edict is hidden (no model) and not
 * solid until Enable; at every map change the new map's edicts are hidden again. Not yet: an actor the CHIM window
 * spawns after the map change, and a CHIM static without an edict (they keep showing). */
#define OBJECTS 1024
typedef struct {
    uint32_t ref;
    unsigned char disabled,lock_set,level,last_level;   /* level 0 unlocked .. 100 */
    unsigned char stolen;                               /* PICKUP-PLACED-58: taken by the player from an owner */
    int entity,map;                                     /* the edict hidden, on attach number MAP */
    float model,solid;                                  /* what it had before */
} object_t;
static object_t objects[OBJECTS];static int object_count;
static void object_activate(uint32_t reference);
static void shown_state(edict_t *e,float *model,float *solid);
static unsigned long objects_hidden,objects_full;
static object_t *object_find(uint32_t ref,int create){
    int i;
    for(i=0;i<object_count;i++)if(objects[i].ref==ref)return &objects[i];
    if(!create)return NULL;
    if(object_count==OBJECTS){objects_full++;return NULL;}
    memset(&objects[object_count],0,sizeof(object_t));objects[object_count].ref=ref;objects[object_count].entity=-1;
    return &objects[object_count++];
}
static uint32_t target_reference(int instance,int target){
    aw_mwvm_instance_t *in;
    if(target==AW_MWVM_PLAYER)return 0;      /* the player is never disabled or locked */
    if(target==AW_MWVM_SELF){in=AW_MwvmInstance(instance);return in?in->reference:0;}
    return AW_MwvmObjectReference(target);
}
/* TAKEN-LIGHT-FLAME-61: REF's placements of the CHIM exterior world (no edict; the loaded areas' effect links name
 * them) out (HIDE 1) or back (0); the placements named (0: none outdoors here). CHIM-GONE-LIST-64-CAP-68: every piece
 * the rows name, however many (aw_inventory.c AW_AreaEffectHide; an array of 16 pieces before) */
static int exterior_hide(uint32_t ref,int hide){
    return AW_AreaEffectHide(ref,hide);
}
/* PLAZA-FABRICANTS-LIVE-AT-START-67: E, about to be hidden by a Disable, leaves a fight it is in alive (the StopCombat
 * route); the fights it would start later are refused by the combat layer itself (aw_combat.c AW_CombatEngage) */
static unsigned long disabled_fights_ended;
static void disabled_fight_end(edict_t *e){
    const aw_fighter_t *f=e && !e->free?AW_CombatFighter(e):NULL;
    if(f && !f->dead && aw_mwscript_combat_end && aw_mwscript_combat_end(e))disabled_fights_ended++;
}
static void object_hide(object_t *o){
    int number=entity_of_reference(o->ref);edict_t *e=edict_of(number);
    exterior_hide(o->ref,1);
    ChimRoom_Hide(o->ref,1);           /* its placements in a CHIM room (no edict) leave too */
    if(!e || e->free)return;
    /* PLAZA-FABRICANTS-LIVE-AT-START-67: an actor disabled in a fight leaves it first (its standing model back from
     * the fight's mover), so what is kept to show again is its own model; OpenMW's disabled reference fights nobody.
     * A body keeps its slot (it holds the corpse, not a fight). */
    disabled_fight_end(e);
    if(o->entity!=number || o->map!=attached_map || e->v.modelindex){
        float m,s;shown_state(e,&m,&s);o->model=m;o->solid=s;o->entity=number;o->map=attached_map;
    }
    e->v.modelindex=0;e->v.solid=SOLID_NOT;SV_LinkEdict(e,false);objects_hidden++;
}
static void object_show(object_t *o){
    edict_t *e=edict_of(o->entity);
    exterior_hide(o->ref,0);
    ChimRoom_Hide(o->ref,0);
    if(!e || e->free || o->map!=attached_map)return;    /* hidden on another map: this one never hid it */
    e->v.modelindex=o->model;e->v.solid=o->solid;SV_LinkEdict(e,false);o->entity=-1;
}
/* --- CELL-CHANGES-59: the object state on the world change list (aw_ledger.h; the default, aw_placed ledger on). One
 * sorted list for the whole world keyed by the stable reference id, every exterior cell, room and CHIM frame alike,
 * kept for the session and written into the save (feature 32). TAKEN (the player took it) and DISABLED (a script's
 * Disable) are separate fields, so Enable never brings back a taken item (SAVE-TAKEN-DISABLED-ONE-FLAG-59); there is no
 * 1,024-object or 2,048-entry ceiling. The fixed table above is the old method, kept selectable (aw_placed ledger off).
 * An edict hidden on this map keeps what it had here, to be shown again by an Enable on the same map. --- */
typedef struct {uint32_t ref;int entity,map;float model,solid;} hidden_t;
#define HIDDEN_BYTES 20
AW_RESIDENT_GROWS("hidden edicts of the loaded map (CELL-CHANGES-59)",MAX_EDICTS,HIDDEN_BYTES);
static hidden_t *hidden;static int hidden_count,hidden_capacity;
static unsigned long ledger_hidden,ledger_refused;
extern int (*aw_object_drawn)(unsigned reference);
static long map_cell_number(void);
static hidden_t *hidden_find(uint32_t ref,int create){
    int i;hidden_t *grown;
    for(i=0;i<hidden_count;i++)if(hidden[i].ref==ref && hidden[i].map==attached_map)return &hidden[i];
    if(!create)return NULL;
    if(hidden_count==hidden_capacity){
        if(hidden_capacity+64>MAX_EDICTS ||
           !(grown=(hidden_t *)AW_TryRealloc(hidden,(unsigned long)(hidden_capacity+64)*sizeof(hidden_t))))return NULL;
        hidden=grown;hidden_capacity+=64;
    }
    memset(&hidden[hidden_count],0,sizeof(hidden_t));
    hidden[hidden_count].ref=ref;hidden[hidden_count].entity=-1;hidden[hidden_count].map=attached_map;
    return &hidden[hidden_count++];
}
/* CENSUS-PAPERS-INVISIBLE-65: what an edict shows when it is switched back on. An edict another rule had already
 * hidden (the opening's papers: aw_opening.c AW_OpeningSpawn clears their model until their step) kept model 0 here,
 * so a script's Enable gave back their use and name but nothing drawn. The model comes from its own model name then,
 * and the solidity from its kind (a brush model "*N" solid as a brush, any other as a box). */
static void shown_state(edict_t *e,float *model,float *solid){
    *model=e->v.modelindex;*solid=e->v.solid;
    if(!*model && e->v.model && pr_strings[e->v.model]){
        const char *name=pr_strings+e->v.model;
        *model=(float)SV_ModelIndex((char *)name);
        if(*solid==SOLID_NOT)*solid=name[0]=='*'?SOLID_BSP:SOLID_BBOX;
    }
}
/* REF leaves this map: its edict (what it had is kept to show it again) and its CHIM room placements */
static void ledger_hide(uint32_t ref){
    int number=entity_of_reference(ref);edict_t *e=edict_of(number);hidden_t *h;
    exterior_hide(ref,1);
    ChimRoom_Hide(ref,1);
    if(!e || e->free || hidden_find(ref,0))return;
    if(!(h=hidden_find(ref,1))){ledger_refused++;return;}
    disabled_fight_end(e);             /* PLAZA-FABRICANTS-LIVE-AT-START-67: out of its fight, its own model kept */
    h->entity=number;shown_state(e,&h->model,&h->solid);
    e->v.modelindex=0;e->v.solid=SOLID_NOT;SV_LinkEdict(e,false);ledger_hidden++;
}
static void ledger_show(uint32_t ref){
    hidden_t *h=hidden_find(ref,0);edict_t *e;
    exterior_hide(ref,0);
    ChimRoom_Hide(ref,0);
    if(!h)return;                      /* hidden on another map: this one never hid it */
    e=edict_of(h->entity);
    if(e && !e->free){e->v.modelindex=h->model;e->v.solid=h->solid;SV_LinkEdict(e,false);}
    *h=hidden[--hidden_count];
}
/* PLAZA-FABRICANTS-LIVE-AT-START-67: a Disable of a reference the list holds disabled already changes nothing on the
 * list (OpenMW 0.51 World::disable returns at once for a reference that is not enabled), but an edict of it that this
 * map still draws is hidden now: drawn while disabled is never right, whichever load spawned it. An entry this map
 * kept for the reference belongs to an edict made again since (it shows a model): it goes, and the drawn edict's own
 * model is kept instead. The common case (the edict hidden already, or none here) costs one binary search of the
 * map's edicts by reference. */
static unsigned long ledger_rehidden;
static void disabled_drawn(uint32_t ref){
    edict_t *e=edict_of(entity_of_reference(ref));hidden_t *h;
    if(!e || e->free || !e->v.modelindex)return;
    if((h=hidden_find(ref,0))!=NULL)*h=hidden[--hidden_count];
    ledger_hide(ref);ledger_rehidden++;
}
/* The row of REF, NULL when the list has none */
static aw_ledger_row_t *ledger_row(uint32_t ref){
    int i=AW_LedgerFind(&aw_ledger,ref);
    return i<0?NULL:&aw_ledger.row[i];
}
/* the place of a row made here: where the player stands (the cell, the room or the scene; aw_inventory.c) */
static void ledger_place(aw_ledger_row_t *r){
    int at;int32_t where;
    if(sv_player && AW_PlacedWhere(sv_player->v.origin,&at,&where,NULL))AW_LedgerSetPlace(&aw_ledger,r,at,where);
}
/* a reference's own lock level in the game data (a door's; 0 unlocked or not known, at most 100) */
static int ledger_data_lock(uint32_t ref){
    int level=AW_HingedDoorOriginalLock(ref);
    return level<=0?0:level>100?100:level;
}
/* SCRIPTED-EVENT-FALLING-MAGE-61 (a): an actor a script enables in an area that is loaded already (the CHIM window
 * held it back while disabled) spawns at once, not at its cell's next join (aw_actors.c sets it; NULL: none). The
 * edict an earlier Disable hid on this map is shown again by ledger_show / object_show as before. */
extern void (*aw_actor_enabled)(unsigned reference);
void AW_FallTick(float dt);void AW_FallStatus(void);void AW_FallInit(void);
static unsigned long actors_enabled;
static void enabled(uint32_t ref){if(aw_actor_enabled){aw_actor_enabled(ref);actors_enabled++;}}
static int32_t ledger_object(uint32_t ref,int op,int32_t value){
    aw_ledger_row_t *r=ledger_row(ref);
    switch(op){
    case AWM_ENABLE:
        if(r && (r->fields&AW_LEDGER_DISABLED)){
            r->fields&=~AW_LEDGER_DISABLED;
            if(!(r->fields&AW_LEDGER_TAKEN))ledger_show(ref);   /* a taken item stays taken */
            if(!(r->fields&AW_LEDGER_TAKEN))enabled(ref);       /* an actor of a loaded area spawns at once */
            AW_LedgerTidy(&aw_ledger,ref);
        }
        return 0;
    case AWM_DISABLE:
        if(r && (r->fields&AW_LEDGER_DISABLED)){disabled_drawn(ref);return 0;}
        if(!(r=AW_LedgerPut(&aw_ledger,ref))){ledger_refused++;return 0;}
        r->fields|=AW_LEDGER_DISABLED;ledger_hide(ref);    /* its place: unknown (read on every map) */
        return 0;
    case AWM_GETDISABLED:
        return r && (r->fields&AW_LEDGER_DISABLED);       /* OpenMW: a taken reference is not "disabled" */
    case AWM_LOCK:
        if(!(r=AW_LedgerPut(&aw_ledger,ref))){ledger_refused++;return 0;}
        /* Lock without a level: the level it had last, else its own level in the game data, else 100 */
        if(value<0)value=r->last_lock?r->last_lock:ledger_data_lock(ref)>0?ledger_data_lock(ref):100;
        if(value>100)value=100;
        r->fields|=AW_LEDGER_LOCK;r->lock=(uint8_t)value;if(value)r->last_lock=(uint8_t)value;
        return 0;
    case AWM_UNLOCK:
        if(!(r=AW_LedgerPut(&aw_ledger,ref))){ledger_refused++;return 0;}
        /* the level is kept for a later Lock (OpenMW 0.51 CellRef::unlock keeps it): the list's, else the game data's */
        if((r->fields&AW_LEDGER_LOCK) && r->lock)r->last_lock=r->lock;
        else if(!(r->fields&AW_LEDGER_LOCK) && ledger_data_lock(ref)>0)r->last_lock=(uint8_t)ledger_data_lock(ref);
        r->fields|=AW_LEDGER_LOCK;r->lock=0;
        return 0;
    }
    return 0;
}
static int ledger_take(uint32_t reference,int stolen){
    int number,room;edict_t *e;aw_ledger_row_t *r=ledger_row(reference);
    if(r && (r->fields&(AW_LEDGER_TAKEN|AW_LEDGER_DISABLED)))return 0;
    number=entity_of_reference(reference);e=edict_of(number);
    room=ChimRoom_Hide(reference,1);
    if(!room)room=exterior_hide(reference,1);      /* TAKEN-LIGHT-FLAME-61: a light of the CHIM exterior world */
    if(!room && (!e || e->free) && !(aw_object_drawn && aw_object_drawn(reference)))return 0;
    if(!(r=AW_LedgerPut(&aw_ledger,reference))){if(room){ChimRoom_Hide(reference,0);exterior_hide(reference,0);}
        ledger_refused++;return 0;}
    r->fields|=AW_LEDGER_TAKEN|(stolen?AW_LEDGER_STOLEN:0);
    ledger_place(r);ledger_hide(reference);
    return 1;
}
/* A new map: what an earlier map hid is that map's; the edicts of this map the list says are gone (taken or
 * disabled) are hidden, and the rows of this room or scene and those of no known place take their room placements
 * (no edict) out. Only this map's rows are read: the edicts by reference, the rows by their place. */
static void ledger_attach(void){
    int i,j,n,first,k;long room=map_cell_number();
    static const int kinds[3]={AW_AT_ROOM,AW_AT_SCENE,AW_AT_ANY};int32_t places[3];
    hidden_count=0;
    if(!aw_ledger.count)return;
    for(i=0;i<edict_ref_count;i++){
        k=AW_LedgerFind(&aw_ledger,edict_refs[i].ref);
        if(k>=0 && (aw_ledger.row[k].fields&(AW_LEDGER_TAKEN|AW_LEDGER_DISABLED)))ledger_hide(edict_refs[i].ref);
    }
    places[0]=(int32_t)room;places[1]=AW_MapId(sv.name);places[2]=0;
    for(j=0;j<3;j++){
        if((j==0 && room<=0) || (j==1 && places[1]<0))continue;
        n=AW_LedgerPlace(&aw_ledger,kinds[j],places[j],&first);
        for(i=0;i<n;i++){
            aw_ledger_row_t *r=AW_LedgerPlaceRow(&aw_ledger,first+i);
            if(r && (r->fields&(AW_LEDGER_TAKEN|AW_LEDGER_DISABLED)))ledger_hide(r->key);
        }
    }
}
/* an older save's object entries (feature 8): their one flag meant taken or disabled; read as DISABLED, what it did
 * then (Enable could bring it back), and only for keys the save's own list does not hold */
static void ledger_import(const aw_changes_t *in){
    int i;aw_ledger_row_t *r;
    for(i=0;i<in->count;i++){
        const aw_change_t *e=&in->entry[i];
        if(!(e->flags&(AW_CHANGE_DISABLED|AW_CHANGE_LOCK)) || (e->key&AW_CHANGE_BUILDER) ||
           AW_LedgerFind(&aw_ledger,e->key)>=0)continue;
        if(!(r=AW_LedgerPut(&aw_ledger,e->key))){ledger_refused++;break;}
        if(e->flags&AW_CHANGE_DISABLED)r->fields|=AW_LEDGER_DISABLED;
        if(e->flags&AW_CHANGE_LOCK){
            r->fields|=AW_LEDGER_LOCK;r->lock=r->last_lock=(uint8_t)((e->flags&AW_CHANGE_LOCK_LEVEL)>>AW_CHANGE_LOCK_SHIFT);
        }
    }
    hidden_count=0;
}
static int topic_rows_now(void);
static void script_import(const aw_ledger_t *l);
static unsigned long locals_kept,locals_dropped,locals_refused;
/* WORLD-OBJECT-STATE-NOT-SAVED-59 (pose_keep below): the places scripts gave objects kept, the list's refusals, those put back
 * at map loads */
static unsigned long poses_kept,poses_refused,poses_applied;
/* aw_placed ledger and aw_mwscript_status: the world change list's rows by field, its resident bytes */
void AW_MwscriptLedgerStatus(void){
    int i,n[8]={0,0,0,0,0,0,0,0};
    for(i=0;i<aw_ledger.count;i++){
        unsigned f=aw_ledger.row[i].fields;int k;
        for(k=0;k<8;k++)if(f&(1U<<k))n[k]++;
    }
    Con_Printf("world change list %s: %d rows (taken %d, disabled %d, locks %d, stolen %d, moved %d, drops %d, "
               "open doors %d), %d stolen pairs, %lu bytes resident, %lu refused; this map hid %d edicts (%lu in the "
               "session, %lu not kept)\n",
               aw_ledger_on?"on":"off (the fixed tables)",aw_ledger.count,n[0],n[1],n[2],n[3],n[4],n[5],n[7],
               aw_ledger.stolen_count,AW_LedgerResident(&aw_ledger)+(unsigned long)hidden_capacity*sizeof(hidden_t),
               aw_ledger.refused,hidden_count,ledger_hidden,ledger_refused);
    /* PLAZA-FABRICANTS-LIVE-AT-START-67: every server spawn attaches its map again (the same map's too); a drawn edict
     * of a disabled reference that its next Disable hid (0 is right: the map's attach hid them all) */
    Con_Printf("  map attach: %lu server spawns, %lu maps attached; %lu edicts of a disabled reference hidden again by "
               "a Disable\n",server_spawns,(unsigned long)attached_map,ledger_rehidden);
    /* slice 4: the script and dialogue tables (the globals, quests and topics as of the last save or load) against the
     * game's own counts, and the named facts */
    Con_Printf("  slice 4: %d globals changed (of %d), %d quest stages (of %d quests), %d topics known (of %d), "
               "%d dispositions, %d named facts\n",aw_ledger.value_count[AW_LEDGER_GLOBALS],AW_MwvmGlobalCount(),
               aw_ledger.value_count[AW_LEDGER_QUESTS],AW_MwvmTopicCount(),aw_ledger.value_count[AW_LEDGER_TOPICS],
               topic_rows_now(),aw_ledger.value_count[AW_LEDGER_DISPOSITIONS],aw_ledger.fact_count);
    /* slice 5: the scripts' locals and the global scripts whose running state changed, as of the last save or load */
    Con_Printf("  slice 5: %d script locals kept, %d global scripts started or stopped (last save: %lu kept, %lu "
               "refused; last load: %lu dropped)\n",aw_ledger.local_count,aw_ledger.script_count,locals_kept,
               locals_refused,locals_dropped);
    /* slice 6: the actors' rows (killed, moved with health, hostile) and the live actor records now */
    {int dead=0,moved=0,fight=0,live,changed=0;
     for(i=0;i<aw_ledger.actor_count;i++){dead+=aw_ledger.actor[i].dead;moved+=aw_ledger.actor[i].moved;fight+=aw_ledger.actor[i].fight;}
     live=AW_ActorStateLive(&changed);
     Con_Printf("  slice 6: %d actor rows (%d dead, %d moved, %d hostile); %d actor records live, %d changed\n",
                aw_ledger.actor_count,dead,moved,fight,live,changed);
     for(i=0;i<aw_ledger.actor_count && i<16;i++){
         const aw_ledger_actor_t *a=&aw_ledger.actor[i];
         Con_Printf("  actor %lu%s%s%s%s health %.0f room %ld died %.1f h\n",(unsigned long)a->key,a->dead?" dead":"",
                    a->moved?" moved":"",a->fight?" hostile":"",a->pick?" levelled roll":"",a->health,(long)a->room,a->died);
     }}
    /* slice 7: respawn and migration */
    {const aw_ledger_events_t *v=&aw_ledger_events;
     Con_Printf("  slice 7: respawn: %lu containers refilled in %lu place loads, %lu actors back; %d places with a refill "
                "time, %d references with a record hash, %d content files; game hours now %.1f\n",v->containers,v->places,
                v->actors,aw_ledger.stamp_count,aw_ledger.ident_count,aw_ledger.file_count,AW_LedgerGameHours());
     if(v->migrations)
         Con_Printf("  slice 7: last load of other game data dropped %lu changes (objects %lu, containers %lu, ranks %lu, "
                    "dispositions %lu, locals %lu, actors %lu, levelled rolls %lu, drops %lu, stolen %lu; content files "
                    "missing %lu; actor records %lu)\n",v->migrated_all,v->migrated.objects,v->migrated.containers,
                    v->migrated.ranks,v->migrated.dispositions,v->migrated.locals,v->migrated.actors,v->migrated.picks,
                    v->migrated.drops,v->migrated.stolen,v->migrated.files,v->records);}
    /* WORLD-OBJECT-STATE-NOT-SAVED-59 */
    Con_Printf("  objects moved by scripts: %d kept with their turn and size; %lu places kept, %lu put back at map loads, "
               "%lu not kept\n",aw_ledger.pose_count,poses_kept,poses_applied,poses_refused);
    for(i=0;i<aw_ledger.value_count[AW_LEDGER_DISPOSITIONS] && i<16;i++)
        Con_Printf("  ref %lu disposition %ld\n",(unsigned long)aw_ledger.value[AW_LEDGER_DISPOSITIONS][i].key,
                   (long)aw_ledger.value[AW_LEDGER_DISPOSITIONS][i].value);
    /* slice 2: the locks and open doors of the list, and the stolen pairs (item, owner, count), the first 16 each */
    for(i=0,n[0]=0;i<aw_ledger.count && n[0]<16;i++){
        const aw_ledger_row_t *r=&aw_ledger.row[i];
        if(!(r->fields&(AW_LEDGER_LOCK|AW_LEDGER_OPEN)))continue;
        n[0]++;
        if(r->fields&AW_LEDGER_LOCK)
            Con_Printf("  ref %lu %s lock %d (last %d)%s\n",(unsigned long)r->key,r->lock?"locked":"unlocked",(int)r->lock,
                       (int)r->last_lock,(r->fields&AW_LEDGER_OPEN)?" open":"");
        else Con_Printf("  ref %lu door open\n",(unsigned long)r->key);
    }
    for(i=0;i<aw_ledger.stolen_count && i<16;i++)
        Con_Printf("  stolen %s from %s%s: %ld\n",aw_ledger.stolen[i].item,aw_ledger.stolen[i].faction?"faction ":"",
                   aw_ledger.stolen[i].owner,(long)aw_ledger.stolen[i].count);
}
/* CELL-CHANGES-59 slice 2: a hinged door's pose on the world change list (aw_hinged_door.c through aw_door_open). SET
 * 1: it opens (the use turns it open), 0: it closes (the row goes when nothing else is on it), -1: asks, 1 when the
 * list holds it open. The use's direction is recorded at the use, so a save taken while it turns keeps where it goes
 * (OpenMW 0.51 keeps a door's state on its reference). With the list off (the old method) no door pose is kept: -1. */
static int door_open(unsigned reference,int set){
    aw_ledger_row_t *r;
    if(!aw_ledger_on || !reference || reference>0xFFFFFFu)return -1;
    r=ledger_row(reference);
    if(set<0)return r && (r->fields&AW_LEDGER_OPEN)?1:0;
    if(set){
        if(r && (r->fields&AW_LEDGER_OPEN))return 1;
        if(!(r=AW_LedgerPut(&aw_ledger,reference))){ledger_refused++;return 0;}
        r->fields|=AW_LEDGER_OPEN;ledger_place(r);
        return 1;
    }
    if(r && (r->fields&AW_LEDGER_OPEN)){r->fields&=~AW_LEDGER_OPEN;AW_LedgerTidy(&aw_ledger,reference);}
    return 0;
}
/* MWSCRIPT-SETDELETE-STOPS-66 (OpenMW 0.51 miscextensions.cpp OpSetDelete, worldimp.cpp deleteObject / undeleteObject;
 * our own code): SetDelete 1 deletes the reference for good: its count is 0, as an item the player took (TAKEN on its
 * row, saved), so Enable never brings it back, it leaves the scene and its local script stops; the map's attach binds
 * no script to a deleted reference. SetDelete 0 undeletes it: shown again (its script binds at the next map load). The
 * script stops after the frame's run (a script may delete its own object): DELETED_FLUSH. */
#define DELETED_PENDING 32
static uint32_t deleted_pending[DELETED_PENDING];static int deleted_count;
static unsigned long objects_deleted,objects_undeleted,deleted_refused;
/* a deleted reference's script stops: a game-file placement's values are parked (SetDelete 0 may undelete it); a
 * script-made copy's (AW_ACTORS_PLACED: a projectile a trap fired, a summoned creature) are forgotten with it, so the
 * parking store the build planned does not fill with gone copies (EXPANSION-SCRIPT-LIMITS-66) */
static void deleted_script(uint32_t ref){
    if(ref>=AW_ACTORS_PLACED && ref<=(AW_ACTORS_PLACED|0xFFFFF))AW_MwvmForget(ref);else AW_MwvmDetach(ref);
}
static void placed_gone(uint32_t ref);
static void deleted_flush(void){
    int i;
    for(i=0;i<deleted_count;i++)deleted_script(deleted_pending[i]);
    for(i=0;i<deleted_count;i++)placed_gone(deleted_pending[i]);   /* a script-made reference leaves for good (v0.0.67) */
    deleted_count=0;
}
static int object_deleted(uint32_t ref){
    aw_ledger_row_t *r=aw_ledger_on && ref?ledger_row(ref):NULL;
    return r && (r->fields&AW_LEDGER_TAKEN) && !(ref&AW_LEDGER_PLAYER);
}
static void object_set_deleted(uint32_t ref,int deleted){
    aw_ledger_row_t *r=ledger_row(ref);
    if(deleted){
        if(r && (r->fields&AW_LEDGER_TAKEN))return;
        if(!(r=AW_LedgerPut(&aw_ledger,ref))){deleted_refused++;return;}
        r->fields|=AW_LEDGER_TAKEN;ledger_place(r);ledger_hide(ref);objects_deleted++;
        if(deleted_count<DELETED_PENDING)deleted_pending[deleted_count++]=ref;else deleted_script(ref);
        return;
    }
    if(!r || !(r->fields&AW_LEDGER_TAKEN))return;
    r->fields&=~(AW_LEDGER_TAKEN|AW_LEDGER_STOLEN);objects_undeleted++;
    if(!(r->fields&AW_LEDGER_DISABLED)){ledger_show(ref);enabled(ref);}
    AW_LedgerTidy(&aw_ledger,ref);
}
static int32_t object_op(uint32_t ref,int op,int32_t value);
static int32_t host_object(int instance,int target,int op,int32_t value){
    uint32_t ref=target_reference(instance,target);
    if(!ref)return 0;
    return object_op(ref,op,value);
}
/* CELL-CHANGES-59 slice 2: a lock change that is not a script's own line (aw_hinged_door.c through aw_object_lock):
 * the player's key opening a lock (OpenMW 0.51 mwclass/door.cpp and container.cpp: the key unlocks the reference, its
 * level kept for a later Lock), and the console's Lock / Unlock on the door under the crosshair. LOCK 1: Lock LEVEL
 * (-1: the level it had last); 0: Unlock. The same path as a script's, so it is kept and saved the same way. */
int AW_ObjectLock(unsigned reference,int lock,int level){
    if(!reference || reference>0xFFFFFFu)return 0;
    object_op(reference,lock?AWM_LOCK:AWM_UNLOCK,lock?level:0);
    return 1;
}
/* OPENING-SHIP-DOCK-SCRIPTS-HAND-ACTED-69 (aw_opening.c aw_opening_disable): a script's Disable of REFERENCE, done by
 * the opening for what the clerk's script disables on a map that is not loaded when it runs; 1 done */
static int opening_disable(unsigned reference){
    if(!reference || reference>0xFFFFFFu)return 0;
    object_op(reference,AWM_DISABLE,0);
    return 1;
}
static int32_t object_op(uint32_t ref,int op,int32_t value){
    object_t *o;
    if(aw_ledger_on && op!=AWM_ACTIVATE && op!=AWM_GETLOCKED)return ledger_object(ref,op,value);
    switch(op){
    case AWM_ENABLE:
        if((o=object_find(ref,0))!=NULL && o->disabled){o->disabled=0;object_show(o);enabled(ref);}
        return 0;
    case AWM_DISABLE:
        if((o=object_find(ref,1))!=NULL && !o->disabled){o->disabled=1;object_hide(o);}
        return 0;
    case AWM_GETDISABLED:
        return (o=object_find(ref,0))!=NULL && o->disabled;
    case AWM_LOCK:
        if(!(o=object_find(ref,1)))return 0;
        /* Lock without a number: the level it had last (100 when it never had one), as the original */
        if(value<0)value=o->last_level?o->last_level:100;
        if(value>100)value=100;
        o->lock_set=1;o->level=(unsigned char)value;if(value)o->last_level=(unsigned char)value;
        return 0;
    case AWM_UNLOCK:
        if(!(o=object_find(ref,1)))return 0;
        if(o->lock_set && o->level)o->last_level=o->level;
        o->lock_set=1;o->level=0;
        return 0;
    case AWM_ACTIVATE:
        object_activate(ref);
        return 0;
    case AWM_GETLOCKED:{
        /* a door no script has locked: its lock in the game data */
        int original=AW_HingedDoorOriginalLock(ref);
        return AW_ObjectLockLevel(ref,original>0?original:0)>0;}
    }
    return 0;
}
/* Activation (the original's rule): the player's use of an object whose attached script reads OnActivate goes to
 * the script (OnActivate reads 1 on its next run) and the object does nothing until the script's Activate. Off
 * with the scripts off; a script the engine carries by hand (the census office) is never attached.
 * CAPTAIN-EXIT-DOOR-DEAD-AFTER-REENTRY-66: only while the script holds the use (it read OnActivate since its own
 * Activate, aw_mwvm.c AW_MwvmUse; OpenMW 0.51 mwworld/refdata.cpp): a script that returns before its OnActivate line
 * (the census doors' "done" check, after their first opening) leaves the object its own use, every time after. */
static unsigned long intercepted,activated;
/* ROOM-SCRIPTED-ACTIVATOR-NO-USE-68 (REF-IDENTITY-MERGED-MASTER-66, as chim_room.c RoomRefIs): a script's instance is
 * bound under the merged master's number of an expansion's reference (master index x 2^22 + number: its BIND row); the
 * focus rows, the use table and the saves name it by the stable id (master index x 2^20 + number). The other form of
 * REFERENCE (itself for a base game number, which is both): the Halls of Penumbra's ice wall is 8417459 to its script
 * and 2126003 to its focus row, so E on the row reached no script. */
static uint32_t ref_other_form(uint32_t r){
    if(r>=(1u<<22) && r<(3u<<22))return ((r>>22)<<20)|(r&0x3FFFFFu);
    if(r>=(1u<<20) && r<(3u<<20))return ((r>>20)<<22)|(r&0xFFFFFu);
    return r;
}
int AW_MwvmTakesUse(uint32_t reference);    /* aw_mwvm.c */
extern int (*aw_inventory_takes_use)(unsigned reference);    /* aw_inventory.c */
static int object_intercept(unsigned reference){
    uint32_t other=ref_other_form(reference);
    if(!mwscript.value || !resident || !reference || (!AW_MwvmUse(reference) && (other==reference || !AW_MwvmUse(other))))
        return 0;
    intercepted++;
    return 1;
}
/* ROOM-SCRIPTED-ACTIVATOR-NO-USE-68: 1 while REFERENCE's script would take the player's use (object_intercept without
 * the use): a named activator under the crosshair is then a thing to use, not a name alone */
static int object_takes_use(unsigned reference){
    if(!mwscript.value || !resident || !reference)return 0;
    return AW_MwvmTakesUse(reference) || (ref_other_form(reference)!=reference && AW_MwvmTakesUse(ref_other_form(reference)));
}
/* E on an object with no NPC under the crosshair (v0.0.57): the scripted placement that reads OnActivate nearest the
 * view's line, within the activation distance (iMaxActivateDist 192 game units, the original's GMST; OpenMW
 * mwworld/worldimp.cpp getMaxActivationDistance) and inside a narrow cone (cos 0.95 against the view). Activators and
 * other placements the CHIM world keeps without an edict are scripts' instances with their positions; the script's
 * OnActivate reads 1 on its next run. 1 when one took the use. Only a script that holds the use now
 * (CAPTAIN-EXIT-DOOR-DEAD-AFTER-REENTRY-66, AWI_TAKES_USE) is a candidate. */
static void to_game_units(const vec3_t local,float out[3]);
int AW_MwscriptUseInView(const float *eye,const float *forward);
int AW_MwscriptUseInView(const float *eye,const float *forward){
    int k,n,best=-1;float best_cos=0.95f,e[3];
    if(!mwscript.value || !resident)return 0;
    to_game_units(eye,e);
    n=AW_MwvmInstanceCount();
    for(k=0;k<n;k++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(k);float d[3],g[3],len,c;vec3_t l;
        if(!in || !(in->flags&AWI_USED) || (in->flags&AWI_GLOBAL) || !in->reference)continue;
        if(!(in->flags&AWI_TAKES_USE))continue;
        VectorCopy(in->origin,l);to_game_units(l,g);
        d[0]=g[0]-e[0];d[1]=g[1]-e[1];d[2]=g[2]-e[2];
        len=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
        if(len>192.0f || len<1.0f)continue;
        d[0]=in->origin[0]-eye[0];d[1]=in->origin[1]-eye[1];d[2]=in->origin[2]-eye[2];
        len=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
        c=(d[0]*forward[0]+d[1]*forward[1]+d[2]*forward[2])/len;
        if(c>best_cos){best_cos=c;best=k;}
    }
    if(best<0 || !AW_MwvmUse(AW_MwvmInstance(best)->reference))return 0;
    intercepted++;
    return 1;
}
static void object_activate(uint32_t reference){
    activated++;
    if(AW_HingedDoorActivate(reference))return;
    if(AW_SceneActivate(reference))return;    /* a load door of this map */
    if(AW_PlacedActivate(reference))return;   /* a placed item: its reader with Take, or taken (the census papers) */
    if(AW_ContainerActivate(reference))return;   /* a container: its lock, trap and strip (CONTAINER-SCRIPT-ACTIVATE-67) */
    {   /* an NPC: its conversation, as E opens it (OpenMW: Activate on an actor is its default use, the dialogue; the
         * census clerk's CharGenClassNPC passes his use on this way; CENSUS-INTRO-SCRIPTS-62). Other objects' own
         * use: not yet */
        int n=entity_of_reference(reference);edict_t *e=edict_of(n);
        /* CONTAINER-SCRIPT-ACTIVATE-67: a dead actor's own use is the search of its body (aw_corpse.c), never a talk. Asked
         * before the kind of actor: a body the game data places dead is an aw_corpse and a creature's an aw_creature, and
         * neither opened before (SCRIPTED-PLACED-BODY-NOT-SEARCHED-79: the dead tax collector by Seyda Neen, whose
         * processusScript takes the use, writes the journal and passes it on) */
        if(e && !e->free && !AW_CorpseActivate(e,reference) && !strcmp(pr_strings+e->v.classname,"aw_npc")){
            if(aw_event_dialogue)AW_DialWindowOpenedBy("a script's Activate");   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 */
            AW_DialWindowTalkTo(e);
            if(aw_event_dialogue)AW_DialWindowOpenedBy(NULL);
        }
    }
}
/* gone from the world: taken or disabled (not drawn, no aim box, no actor spawned) */
int AW_ObjectDisabled(unsigned int reference){
    object_t *o;
    if(aw_ledger_on){aw_ledger_row_t *r=ledger_row(reference);return r && (r->fields&(AW_LEDGER_TAKEN|AW_LEDGER_DISABLED));}
    o=object_find(reference,0);return o && o->disabled;
}
/* PICKUP-PLACED-58: the player takes a placed item. Like the original and OpenMW 0.51 the reference leaves the world
 * for good: here it is disabled (the object state above, kept in saved games, hidden again at every map) and hidden
 * now, its edict or its CHIM room placements. Refused (0) when nothing of it can be hidden on this map, so the item
 * never sits in the inventory and on the table at once. The owner mark stays for the session (CRIME-59). */
/* WORLD-OBJECT-PLACEMENT-59 (aw_placed.c sets it): the reference is one of the placed items drawn by reference to the
 * shared item models; disabling it is what hides it (it is linked only while not disabled). */
int (*aw_object_drawn)(unsigned reference);
/* OnPCAdd (CENSUS-INTRO-SCRIPTS-62; OpenMW 0.51: an item's script reads OnPCAdd 1 once the item is in the player's
 * inventory): every gain of the player's inventory (aw_state.c aw_item_added) is queued (8 a frame) and, before the
 * scripts run, set on the item's script: the placement just taken keeps its own instance, a carried item without one
 * gets the carried instance (aw_mwvm.c AW_MwvmPcAdd). Cost: one hash per gain, a binary search of the PADD rows. */
#define PCADD_QUEUE 8
/* SCRIPT-GAINS-PAST-QUEUE-LOST-72: a gain past the queue (one script's run giving more than PCADD_QUEUE items, as the
 * debug start's 29 do) is not dropped: pcadd_flush starts every carried kind's script (carried_sync, as at a map
 * change), so the item's script runs while carried; only its OnPCAdd 1 is not set. Before, its script did not run until
 * the next map change: on the v0.0.72-dev6 image Keening's and Sunder's never ran after 'dbg aw nerevarine' (their
 * journal C0_Act_C stayed 0). */
static uint32_t pcadd_queue[PCADD_QUEUE],last_taken;static int npcadd,pcadd_past;
static unsigned long pcadd_placed,pcadd_carried,pcadd_overflows,pcadd_own;
static void item_added(const char *id,int32_t count){
    (void)count;
    if(!mwscript.value || !resident)return;
    if(npcadd>=PCADD_QUEUE){pcadd_past=1;return;}
    pcadd_queue[npcadd++]=AW_MwvmTextHash(id,(int)strlen(id));
}
static int census_script(int script);
static void held_recheck(int script);
static void carried_sync(void);
static int carried_owns(const char *id);
static int carried_own_gain(uint32_t hash,int script,int slot);
static void pcadd_flush(void){
    int i,script,slot,r;
    for(i=0;i<npcadd;i++){
        if(!AW_MwvmPcAddRow(pcadd_queue[i],&script,&slot))continue;
        held_recheck(script);   /* taken from a container or a body: its held instance there stops */
        if(census_script(script))AW_MwvmScriptHold(script,AW_CensusLegacy());   /* the ring on the old path */
        /* ITEM-SCRIPT-RUNS-TWICE-72: a kind worn this session takes the gain on its own instance, no carried run */
        if(!last_taken && carried_own_gain(pcadd_queue[i],script,slot)){pcadd_own++;continue;}
        if((r=AW_MwvmPcAdd(last_taken,script,slot))!=0){
            if(r==1)pcadd_placed++;else pcadd_carried++;}
    }
    npcadd=0;last_taken=0;
    if(pcadd_past){pcadd_past=0;pcadd_overflows++;carried_sync();}   /* SCRIPT-GAINS-PAST-QUEUE-LOST-72 */
}
/* MWSCRIPT-UNPLACED-ATTACH-62 (OpenMW 0.51 runs the script of every item in the player's inventory, and an item's
 * script ends with the item there): the last of an item leaving the inventory is queued (8 a frame, as the gains) and
 * its carried instance stops unless another carried item names the same script; at every map change (a load comes
 * with one) each carried kind's script runs (carried_sync: one hash and one binary search per kind carried, never a
 * file read). A placement the player took that runs its own instance on this map is not doubled. */
#define CARRIED_QUEUE 8
static uint32_t removed_queue[CARRIED_QUEUE];static int nremoved;
static unsigned long carried_started,carried_stopped,carried_syncs;
static void item_removed(const char *id){
    if(!mwscript.value || !resident || nremoved>=CARRIED_QUEUE)return;
    removed_queue[nremoved++]=AW_MwvmTextHash(id,(int)strlen(id));
}
/* 1 when an item of the inventory other than HASH names SCRIPT */
static int carried_other(int script,uint32_t hash){
    int i,s,slot;
    for(i=0;i<aw_state.items.count;i++){
        const char *id;uint32_t h;
        if(AW_ITEM_ROW(&aw_state,i)->value<=0)continue;
        id=AW_ITEM_ID(&aw_state,i);h=AW_MwvmTextHash(id,(int)strlen(id));
        if(h!=hash && AW_MwvmPcAddRow(h,&s,&slot) && s==script)return 1;
    }
    return 0;
}
static void removed_flush(void){
    int i,script,slot;
    for(i=0;i<nremoved;i++)
        if(AW_MwvmPcAddRow(removed_queue[i],&script,&slot) && !carried_other(script,removed_queue[i]) &&
           AW_MwvmCarriedStop(script))carried_stopped++;
    nremoved=0;
}
static void carried_sync(void){
    int i,script,slot;
    carried_syncs++;
    for(i=0;i<aw_state.items.count;i++){
        const char *id;
        if(AW_ITEM_ROW(&aw_state,i)->value<=0)continue;
        id=AW_ITEM_ID(&aw_state,i);
        if(!AW_MwvmPcAddRow(AW_MwvmTextHash(id,(int)strlen(id)),&script,&slot) || AW_MwvmScriptAttached(script))continue;
        /* ITEM-SCRIPT-RUNS-TWICE-72: a worn item's own instance is detached during a map change and attached again
         * by carried_tick after this, so the check above misses it: its script gets no carried run beside it */
        if(carried_owns(id))continue;
        if(census_script(script))AW_MwvmScriptHold(script,AW_CensusLegacy());
        if(AW_MwvmPcAdd(0,script,AW_MWVM_NO_SLOT)==2)carried_started++;
    }
}
int AW_ObjectTake(unsigned int reference,int stolen){
    object_t *o;int number;edict_t *e;int room;
    if(!reference || reference>0xFFFFFFu || AW_ObjectDisabled(reference))return 0;
    last_taken=reference;   /* the placement whose item the queued OnPCAdd belongs to (pcadd_flush) */
    if(aw_ledger_on)return ledger_take(reference,stolen);       /* CELL-CHANGES-59: TAKEN on the world change list */
    number=entity_of_reference(reference);e=edict_of(number);
    room=ChimRoom_Hide(reference,1);
    if(!room)room=exterior_hide(reference,1);
    if(!room && (!e || e->free) && !(aw_object_drawn && aw_object_drawn(reference)))return 0;
    if(!(o=object_find(reference,1))){if(room){ChimRoom_Hide(reference,0);exterior_hide(reference,0);}return 0;}
    o->disabled=1;o->stolen=stolen?1:0;object_hide(o);
    return 1;
}
int AW_ObjectLockLevel(unsigned int reference,int original){
    object_t *o;
    if(aw_ledger_on){aw_ledger_row_t *r=ledger_row(reference);return r && (r->fields&AW_LEDGER_LOCK)?r->lock:original;}
    o=object_find(reference,0);
    return o && o->lock_set?o->level:original;
}
/* Saved games: merged by key into the change list the actors exported. With the world change list on, the objects
 * are its rows (feature 32, aw_save.c) and nothing is added here: the list holds the actors alone, so it never fills
 * over the objects and refuses the save (SAVE-CHANGES-FULL-REFUSES-SAVE-59); it grows from the heap
 * (SAVE-CHANGE-ENTRIES-FIXED-TABLES-72), so the old path's objects never meet a 2,048-entry table either. */
static int objects_export(aw_changes_t *out){
    int i,j;uint32_t flags,key;
    if(aw_ledger_on)return out->count;
    for(i=0;i<object_count;i++){
        const object_t *o=&objects[i];
        flags=(o->disabled?AW_CHANGE_DISABLED:0)|
              (o->lock_set?AW_CHANGE_LOCK|((uint32_t)o->level<<AW_CHANGE_LOCK_SHIFT):0);
        if(!flags || !o->ref || o->ref>0xFFFFFFu)continue;
        key=AW_SaveChangeKey(o->ref);
        for(j=0;j<out->count;j++)if(out->entry[j].key==key)break;
        if(j==out->count && !AW_SaveChangeAdd(out,key))return -1;
        out->entry[j].flags=(out->entry[j].flags&~(AW_CHANGE_DISABLED|AW_CHANGE_LOCK|AW_CHANGE_LOCK_LEVEL))|flags;
    }
    return out->count;
}
static void objects_import(const aw_changes_t *in){
    int i;object_t *o;
    if(aw_ledger_on){ledger_import(in);map_model=NULL;return;}
    object_count=0;
    for(i=0;i<in->count;i++){
        const aw_change_t *e=&in->entry[i];
        if(!(e->flags&(AW_CHANGE_DISABLED|AW_CHANGE_LOCK)) || (e->key&AW_CHANGE_BUILDER))continue;
        if(!(o=object_find(e->key,1)))break;
        o->disabled=(e->flags&AW_CHANGE_DISABLED)?1:0;
        if(e->flags&AW_CHANGE_LOCK){
            o->lock_set=1;o->level=(unsigned char)((e->flags&AW_CHANGE_LOCK_LEVEL)>>AW_CHANGE_LOCK_SHIFT);
            o->last_level=o->level;
        }
    }
    map_model=NULL;   /* the loaded map attaches again: its disabled edicts are hidden there */
}

/* --- the actor record (v0.0.54; aw_actorstate.c, docs/ACTOR_STATE.md): the actor table's rows are read through one
 * handle on the file kept open for the session; the live records are the actor state's. The scripts' actor calls
 * act on it with OpenMW's rules; the player's stats are the character sheet's (aw_character), read into the
 * player's record before a call and written back after; an NPC in a fight keeps its health, magicka and fatigue
 * in its fighter sheet (aw_combat.c) until combat reads the record itself, so both are kept the same here. --- */
int (*aw_mwscript_combat_end)(struct edict_s *e);
int (*aw_mwscript_wander)(struct edict_s *e,int distance,int duration,int hour,const unsigned char idle[8],int repeat);
/* The ambient tables' current AI package of an actor (aw_ambient.h AW_AmbientAiPackage, assigned in AW_AmbientInit):
 * OpenMW's package number (-1 none, 0 Wander, ...) and *DONE once it has run out; NULL: -1 and 0. The ambient tables
 * move the scripts' state generation when a package starts or ends (AW_MwvmStateChanged). */
int (*aw_mwscript_ai_package)(struct edict_s *e,int *done);
int (*aw_mwscript_travel)(struct edict_s *e,const float to[3]);
void (*aw_mwscript_travel_by)(struct edict_s *e,const char *script,int topic,const char *quest,long index,
                              const char *dialogue,long entry);
int (*aw_mwscript_follow)(struct edict_s *e,struct edict_s *target,float hours,const float *final);
int (*aw_mwscript_packages_export)(unsigned char *out,int capacity);
int (*aw_mwscript_packages_import)(const unsigned char *data,int bytes);
static unsigned long travels,travels_refused,follows,follows_refused,positions,positions_refused;
static FILE *actor_file;static long actor_base;static int actors_failed,dagoth_ur_1=-2;
static unsigned long actor_calls,actor_misses,combat_starts,combat_stops,wanders;
static unsigned long combat_between,combat_refused;   /* COMBAT-ACTOR-VS-ACTOR-62: fights between two actors started, refused */
/* BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75: the disk wait of the actor table's reads (aw_spike.h counts every file call;
 * the table is a file kept open, which the long-frame line does not name), seconds since the start; 0 in a host build
 * (no wait counter there, as aw_combat.c disk_wait) */
#ifdef AMIGA
#define actor_disk_wait() (aw_wait_time[AW_WAIT_DISK])
#else
#define actor_disk_wait() 0.0
#endif
static double actor_wait;
static int actor_read(void *context,uint32_t offset,void *out,uint32_t bytes){
    double w=actor_disk_wait();int bad;
    (void)context;
    bad=!actor_file || fseek(actor_file,actor_base+(long)offset,SEEK_SET) || fread(out,1,bytes,actor_file)!=bytes;
    actor_wait+=actor_disk_wait()-w;
    return bad;
}
double AW_MwscriptActorWait(void){return actor_wait;}
static int area_stats_source(uint32_t reference,struct aw_stat_block_s *out){
    return AW_AreaActorStats((unsigned)reference,0,out);
}
/* the area load's maker (aw_inventory.c aw_area_actor_make): REFERENCE 0 asks only whether it can make records */
static int area_actor_make(unsigned reference,int actb_row,const unsigned char *section,long bytes,long offset,
                           const unsigned char *shared,long shared_bytes){
    aw_stat_block_t b;
    if(!AW_ActorStatsSwitch(-1) || !AW_MwscriptActors())return -1;
    if(!reference)return 0;
    return AW_StatDecodeAt(section,bytes,offset,shared,shared_bytes,&b) &&
           AW_ActorFromStats((uint32_t)reference,actb_row,&b)!=NULL;
}
extern int (*aw_area_actor_make)(unsigned,int,const unsigned char *,long,long,const unsigned char *,long);
extern int (*aw_area_stat_decode_at)(const unsigned char *,long,long,const unsigned char *,long,aw_stat_block_t *);
extern int (*aw_area_stat_decode)(const unsigned char *,long,uint32_t,const unsigned char *,long,aw_stat_block_t *);
/* combat's sheets read the being's stat block (the combat reader on the one API): the record's level, attributes,
 * skills (a creature's by specialization), health, magicka, fatigue (current at the base), Fight and Flee */
static unsigned long combat_sheets_from_stats;
static void combat_sheet_stats(const char *id,aw_fighter_t *o){
    aw_stat_block_t b;int k;
    if(!AW_ActorStatsSwitch(-1) || !id || !AW_AreaActorStats(0,AW_StatIdHash(id),&b))return;
    o->level=(short)AW_StatRead(&b,AWS_LEVEL);
    for(k=0;k<8;k++){int v=AW_StatRead(&b,AWS_ATTRIBUTE+k);o->attributes[k]=(unsigned char)(v>255?255:v);}
    for(k=0;k<27;k++){int v=AW_StatRead(&b,AWS_SKILL+k);o->skills[k]=(unsigned char)(v>255?255:v);}
    o->health=o->health_max=(float)AW_StatRead(&b,AWS_HEALTH);
    o->magicka=(float)AW_StatRead(&b,AWS_MAGICKA);
    o->fatigue=o->fatigue_max=(float)AW_StatRead(&b,AWS_FATIGUE);
    o->fight=(unsigned char)AW_StatRead(&b,AWS_FIGHT);o->flee=(unsigned char)AW_StatRead(&b,AWS_FLEE);
    combat_sheets_from_stats++;
}
/* ACTOR-STATS-ALL-61: the area tables' hooks into the stat decoder and the actor record */
static void stats_hooks(void){
    aw_area_actor_make=area_actor_make;aw_area_stat_decode_at=AW_StatDecodeAt;aw_area_stat_decode=AW_StatDecode;
    aw_combat_sheet_stats=combat_sheet_stats;
}
#define AW_MWSCRIPT_SECTIONS 64   /* the AWMS directory rows read (tools/mwscript/awms.py ORDER: 40 today) */
int AW_MwscriptActors(void){
    static const aw_actorstate_io_t io={actor_read,NULL};
    /* UNDERWATER-BREATH-62 round three: the directory read whole. It was cut at 32 sections while the file has 39
     * since v0.0.63 (AEFF is the 33rd), so the actor table never found AEFF, AMGE, AENC, APCS: every game spell had
     * "no effects in this build" (Argonian Breathing cast nothing) and no enchantment or starting spell list was
     * read. Static: the 68k stack is small. */
    static unsigned char head[16+16*AW_MWSCRIPT_SECTIONS];int length,n;
    if(AW_ActorStateReady())return 1;
    if(actors_failed)return 0;
    actors_failed=1;
    if(actor_file){fclose(actor_file);actor_file=NULL;}
    /* ARRIVAL-LONG-FRAME-DEV6-59: the actor rows are read by a binary search on disk (a few small reads per actor):
     * a small buffer, not 16 KB refilled at every probe (about 1 s of the first play frame in Seyda Neen) */
    {extern int com_fopen_buffer;com_fopen_buffer=ROW_BUFFER;
     length=COM_FOpenFile(FILE_NAME,&actor_file);
     com_fopen_buffer=0;}
    if(!actor_file || length<16)return 0;
    actor_base=ftell(actor_file);
    if(fread(head,1,16,actor_file)!=16 || memcmp(head,"AWMS",4))return 0;
    n=(head[6]<<8)|head[7];
    if(n>AW_MWSCRIPT_SECTIONS){Con_Printf("Actor table: %d sections in %s, at most %d read: refused.\n",n,FILE_NAME,AW_MWSCRIPT_SECTIONS);return 0;}
    if(fread(head+16,1,16*n,actor_file)!=(size_t)(16*n) || !AW_ActorStateOpen(head,16+16*n,&io))return 0;
    actors_failed=0;
    aw_actor_stats_source=area_stats_source;     /* ACTOR-STATS-ALL-61: a placed actor's record from its area */
    Con_DPrintf("Actor record: %d actors, %lu bytes kept.\n",AW_ActorCount(),AW_ActorStateResident());
    return 1;
}
static int row_of_edict(edict_t *e){
    eval_t *v=e?field_source(e):NULL;
    if(!v || !v->string || !*(pr_strings+v->string))return AW_ACTOR_NONE;
    return AW_ActorFind(pr_strings+v->string);
}
/* each instance's own actor row, found once by its edict's record id: kept on the instance (aw_mwvm_instance_t
 * actor_row, actor_row_ref: the instance table is sized by the build since EXPANSION-SCRIPT-LIMITS-66) */
/* ACTOR-STATS-ALL-61: the player's spells from character creation (OpenMW 0.51 mechanicsmanagerimp.cpp: the chosen
 * race's powers and abilities, the birthsign's spells; the class gives none of its own). Applied when the race or the
 * birthsign is (re)chosen: what the previous choice gave goes, and the abilities and powers of the default player
 * record (the game's "player" NPC) go the first time; spells bought or added by scripts stay. Since v0.0.61 also the
 * starting spells OpenMW autocalculates from the class's skills (autocalcspell.cpp autoCalcPlayerSpells, start_spells
 * below), chosen again when the class is. */
static int applied_race=-2,applied_birth=-2,applied_class=-2,applied_n;static int applied[AWS_SPELLS];
/* PLAYER-START-SPELLS-NOT-KNOWN-61: the starting spells of the class and the skills (OpenMW 0.51 mechanicsmanagerimp.cpp
 * buildPlayer: autoCalcPlayerSpells over the new character's base skills and attributes, aw_cast_rules.c). Computed
 * from the character as creation builds it (race, sex, class, birthsign at level 1), so a later skill gain or a load
 * never changes the set. RACE: the race's spells (never given twice). Into OUT, how many. */
#define START_SPELLS 32
static int start_spells(const int *race,int nrace,int *out,int max){
    aw_start_spell_t *s;aw_start_settings_t set;aw_character_t c=aw_character;
    int rows[START_SPELLS],count,i,k,type,n;float skills[27],attributes[8];char name[8];
    /* PLAYER-START-SPELLS-NOT-KNOWN-61 (v0.0.76): the base skills, as buildPlayer's (npcStats.getSkills(), their base):
     * the rebuild adds an active effect's share (aw_character.h skill_mod) on top, so a load during a Fortify Skill
     * chose the set from the fortified skill */
    memset(c.skill_mod,0,sizeof(c.skill_mod));
    if(!(count=AW_ActorStartSpells(&set,rows,START_SPELLS)) || !AW_CharacterRebuild(&c))return 0;
    /* about 0.5 KB a spell, only while they are chosen (the masters flag 12) */
    if(!(s=(aw_start_spell_t *)AW_TryMalloc(sizeof(aw_start_spell_t)*(unsigned long)count)))return 0;
    for(i=0;i<8;i++)attributes[i]=c.attributes[i];
    for(i=0;i<27;i++)skills[i]=c.skills[i];
    for(i=0;i<count;i++){
        memset(&s[i],0,sizeof(s[i]));s[i].row=rows[i];
        AW_ActorSpellInfo(rows[i],&type,name,sizeof(name),&s[i].cost);
        s[i].flags=AW_ActorSpellFlags(rows[i]);
        s[i].n=AW_ActorSpellEffects(rows[i],s[i].e,AW_MADE_EFFECTS);
        for(k=0;k<s[i].n;k++)if(!AW_ActorMagicEffect(s[i].e[k].effect,&s[i].m[k]))memset(&s[i].m[k],0,sizeof(s[i].m[k]));
    }
    n=AW_CastStartSpells(s,count,&set,skills,attributes,race,nrace,out,max);
    free(s);
    return n;
}
static int start_chosen[START_SPELLS],start_chosen_n=-1;
static aw_actor_t *player_record(void);
void AW_MwscriptStartSpellsReport(void){
    int i,type,cost;char name[32];
    player_record();   /* a race, class or birthsign changed since: chosen again now */
    if(start_chosen_n<0){Con_Printf("Starting spells: no character made in this session.\n");return;}
    Con_Printf("Starting spells from the class and the skills: %d\n",start_chosen_n);
    for(i=0;i<start_chosen_n;i++){
        AW_ActorSpellInfo(start_chosen[i],&type,name,sizeof(name),&cost);
        Con_Printf(" %d %s (cost %d)\n",start_chosen[i],name,cost);
    }
}
/* UNDERWATER-BREATH-62: counts every change of the player's race, birthsign or class spells, so the kept always-active
 * magnitudes (passive_of) are read again: a race swap removes and adds as many spells, the list size alone stays */
static unsigned long creation_generation;
static unsigned long applied_epoch;   /* AW_ActorStateEpoch when applied: a load or New Game empties the record */
static void creation_spells(aw_actor_t *a){
    int want[AWS_SPELLS],n=0,i,j,held[128],h,type,cost,nrace;long tb;const unsigned char *t;char name[8];
    /* UNDERWATER-BREATH-62 (v0.0.63-dev5 release check: an Argonian read Water Breathing 0): the player's record was
     * emptied since the spells were applied (a loaded game, a New Game), so it holds only its base list again:
     * apply from the start, as the first time */
    if(applied_epoch!=AW_ActorStateEpoch()){applied_race=applied_birth=applied_class=-2;applied_n=0;}
    if(!aw_character.valid ||(aw_character.race==applied_race && aw_character.birth==applied_birth &&
                               aw_character.clas==applied_class))return;
    if(!(t=AW_AreaStatsShared(&tb)))return;
    if(aw_character.race>=0 && aw_character.race<aw_race_count)
        n+=AW_StatRaceSpells(t,tb,AW_StatIdHash(aw_races[aw_character.race].id),want+n,AWS_SPELLS-n);
    nrace=n;
    if(aw_character.birth>=0 && aw_character.birth<aw_birth_count)
        n+=AW_StatBirthSpells(t,tb,AW_StatIdHash(aw_births[aw_character.birth].id),want+n,AWS_SPELLS-n);
    {int k=start_spells(want,nrace,want+n,AWS_SPELLS-n<START_SPELLS?AWS_SPELLS-n:START_SPELLS);
     memcpy(start_chosen,want+n,sizeof(int)*(size_t)k);start_chosen_n=k;n+=k;}
    if(applied_race==-2){
        h=AW_ActorSpells(a,held,128);
        for(i=0;i<h;i++){
            int added=0,c;
            /* PLAYER-SPELLS-NOT-SAVED-70: only the default player record's own abilities and powers go; a spell the
             * record's changes hold (a saved game's, a script's) stays */
            for(c=0;c<a->nspells;c++)if(a->spells[c].spell==held[i] && a->spells[c].change>0)added=1;
            for(j=0;j<n && want[j]!=held[i];j++);
            if(!added && j==n && AW_ActorSpellInfo(held[i],&type,name,sizeof(name),&cost) && (type==1 || type==5))
                AW_ActorRemoveSpell(a,held[i]);
        }
    }else for(i=0;i<applied_n;i++){for(j=0;j<n && want[j]!=applied[i];j++);if(j==n)AW_ActorRemoveSpell(a,applied[i]);}
    for(i=0;i<n;i++)if(!AW_ActorHasSpell(a,want[i]))AW_ActorAddSpell(a,want[i]);
    memcpy(applied,want,sizeof(int)*(size_t)n);applied_n=n;applied_race=aw_character.race;applied_birth=aw_character.birth;
    applied_class=aw_character.clas;creation_generation++;applied_epoch=AW_ActorStateEpoch();
    Con_DPrintf("Player spells: %d from the race, the birthsign, the class and the skills (%d starting spells)\n",n,start_chosen_n);
}
static unsigned long god_health_held;   /* GODMODE-LAVA-DEATH-62: script or spell health losses god mode kept back */
unsigned long AW_MwscriptGodHealthHeld(void){return god_health_held;}
static aw_actor_t *player_record(void){
    aw_actor_t *a=AW_ActorPlayer();int i;
    if(!a || !aw_character.valid)return a;
    creation_spells(a);
    for(i=0;i<8;i++){a->attr_base[i]=aw_character.attributes[i];a->attr_mod[i]=(short)(aw_character.modifiers[i]-aw_character.damage[i]);}
    /* MAGIC-STAT-EFFECTS-IN-RULES-72 (aw_character.h skill_mod): the sheet's skills are the modified values; the effects'
     * share is the record's modifier and the rest its base, as the attributes'. After a load or a New Game the share is
     * worked out again from the effects the game holds (the saved skills hold them). Before, the modifier was 0 on every
     * read and the share went into the base: a Damage Skill could never be restored. */
    if(aw_character.skill_mod_generation!=AW_EffectsGeneration()){
        /* PLAYER-FORTIFY-END-AS-DAMAGE-61: a save that holds the skills' parts keeps them as saved; else from the effects,
         * the Drain and Absorb Skill entries as the damage (aw_character.h skill_damage) */
        if(!aw_character.skill_parts_saved){
            short fortify[AW_EFFECTS_DAMAGE_STATS],drain[AW_EFFECTS_DAMAGE_STATS];
            AW_EffectsSkillMods(AW_ACTOR_PLAYER_REF,aw_character.skill_mod);
            AW_EffectsStatParts(AW_ACTOR_PLAYER_REF,fortify,drain);
            for(i=0;i<27;i++)aw_character.skill_damage[i]=drain[8+i];
        }
        aw_character.skill_mod_generation=AW_EffectsGeneration();
    }
    for(i=0;i<27;i++){a->skill_mod[i]=aw_character.skill_mod[i];a->skill_base[i]=(short)AW_CHARACTER_SKILL_BASE(&aw_character,i);}
    /* PLAYER-FORTIFY-END-AS-DAMAGE-61 (aw_effects.h AW_EffectsPlayerDamage): the damage goes out with the record, apart
     * from the modifier, and comes back with it (player_store) */
    {short *d=AW_EffectsPlayerDamage();
     for(i=0;i<8;i++)d[i]=aw_character.damage[i];
     for(i=0;i<27;i++)d[8+i]=aw_character.skill_damage[i];}
    for(i=0;i<3;i++){a->dyn_base[i]=aw_character.maximum[i];a->dyn_cur[i]=aw_character.current[i];}
    if(sv_player)a->dyn_cur[0]=sv_player->v.health;      /* the player's live health is the edict's */
    a->level=(short)aw_character.level;a->kind=0;
    return a;
}
static void player_store(aw_actor_t *a){
    int i,moved=0;float old_max,extra[2]={0,0};
    if(!a || !aw_character.valid)return;
    old_max=aw_character.maximum[0];
    /* MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68: the attributes onto the sheet, and the magicka and fatigue maxima after
     * them when a modified attribute moved (AW_LevelupSheetStore, as OpenMW's setAttribute: a Damage Agility of 32 takes
     * 32 off the fatigue maximum and its Restore gives it back; a script's SetIntelligence moves the magicka maximum),
     * the running Fortify Magicka and Fatigue still counted; the record keeps the sheet's magicka and fatigue */
    for(i=0;i<8 && !moved;i++)moved=a->attr_base[i]+a->attr_mod[i]!=
                                    aw_character.attributes[i]+aw_character.modifiers[i]-aw_character.damage[i];
    if(moved){
        extra[0]=AW_EffectsMagnitude(a->reference,AW_LEVELUP_FORTIFY_MAGICKA,AW_EFFECT_NO_ARG);
        extra[1]=AW_EffectsMagnitude(a->reference,AW_LEVELUP_FORTIFY_FATIGUE,AW_EFFECT_NO_ARG);
    }
    /* PLAYER-FORTIFY-END-AS-DAMAGE-61: the record's damage as it is, the modifier the rest (no guess from the sheet) */
    AW_LevelupSheetStore(&aw_character,a->attr_base,a->attr_mod,a->dyn_base,a->dyn_cur,AW_LevelupMagickaMult(),extra,
                         AW_EffectsPlayerDamage());
    for(i=0;i<27;i++){aw_character.skills[i]=(short)(a->skill_base[i]+a->skill_mod[i]);aw_character.skill_mod[i]=a->skill_mod[i];
                      aw_character.skill_damage[i]=AW_EffectsPlayerDamage()[8+i];}
    aw_character.level=a->level;
    /* GODMODE-LAVA-DEATH-62: every script and spell change of the player's health comes back here (SetHealth,
     * ModCurrentHealth, Damage Health, poison, the elements, a drain of the maximum): in god mode it never falls below
     * the edict's live health (a heal still lands); the maximum caps it only when the change drained the maximum itself
     * (v0.0.63-dev3: a health above an unchanged maximum, 100 of 40, let ModCurrentHealth -50 land) */
    if(sv_player){
        float h=AW_CombatGodHealth(((int)sv_player->v.flags&FL_GODMODE)!=0,sv_player->v.health,a->dyn_cur[0],
                                   a->dyn_base[0]<old_max?a->dyn_base[0]:0);
        /* DBG-VANISH-72: vanish holds the health as god mode does */
        if(AW_Vanished(sv_player))h=AW_CombatGodHealth(1,sv_player->v.health,h,a->dyn_base[0]<old_max?a->dyn_base[0]:0);
        if(h!=a->dyn_cur[0]){god_health_held++;aw_character.current[0]=h;}
        sv_player->v.health=h;
    }
}
/* PLAYER-CASTING-59 (aw_cast.c): the player's record with the sheet's stats when there is a sheet (else the record's
 * own, as a game started straight on a map has), and its changes back to the sheet and the edict */
aw_actor_t *AW_MwscriptPlayerRecord(void){return player_record();}
void AW_MwscriptPlayerStore(aw_actor_t *a){player_store(a);AW_MwvmStateChanged();}
/* PLAYER-CASTING-59 / SPELL-EFFECTS-57: the actors that carry effects, by reference, and their edicts (found once,
 * checked by their aw_ref each time: no edict scan a frame) */
#define FX_EDICTS 16
static aw_actor_t *disposition_restore(aw_actor_t *a);
static uint32_t fx_edict_ref[FX_EDICTS];static int fx_edict_num[FX_EDICTS];
static uint32_t ref_of_edict(edict_t *e){eval_t *v=e?field_ref(e):NULL;return v && v->_float>0?(uint32_t)v->_float:0;}
static void fx_edict_keep(uint32_t ref,edict_t *e){
    int i,k=-1;
    for(i=0;i<FX_EDICTS;i++){if(fx_edict_ref[i]==ref){k=i;break;}if(k<0 && !fx_edict_ref[i])k=i;}
    if(k<0)k=(int)(ref%FX_EDICTS);
    fx_edict_ref[k]=ref;fx_edict_num[k]=NUM_FOR_EDICT(e);
}
static edict_t *fx_edict(uint32_t ref){
    int i;
    for(i=0;i<FX_EDICTS;i++)if(fx_edict_ref[i]==ref){
        edict_t *e;
        if(fx_edict_num[i]<=0 || fx_edict_num[i]>=sv.num_edicts)break;
        e=EDICT_NUM(fx_edict_num[i]);
        if(!e->free && ref_of_edict(e)==ref)return e;
        break;
    }
    return NULL;
}
/* the record of an actor's edict (made from its base when it has none yet), NULL for objects without one */
static aw_actor_t *record_of_edict(edict_t *e){
    uint32_t ref=ref_of_edict(e);int row;
    if(!ref || !AW_MwscriptActors() || (row=row_of_edict(e))==AW_ACTOR_NONE)return NULL;
    return disposition_restore(AW_ActorGet(ref,row,1));
}
/* WEAPON-STRIKE-ENCHANT-NOT-CAST-61 (aw_cast.c): an actor edict's record and its actor table row */
aw_actor_t *AW_MwscriptActorOf(edict_t *e,int *row){
    aw_actor_t *a=record_of_edict(e);
    if(row)*row=a?a->base:AW_ACTOR_NONE;
    return a;
}
/* the effects of RANGE among a spell's N effects (E, their records M) land on TARGET: the player when NULL or
 * sv_player, else the actor whose edict it is (OpenMW spellcasting.cpp inflict): each magnitude rolled once, the
 * cures carried out at once as the scripts' Cast does; a harmful effect on an actor is an attack (AW_CombatSpellHit).
 * How many effects landed; -1 when TARGET has no actor record. */
static unsigned long resists_seen,resists_full,resists_part;static float last_resist;static int last_resist_effect=-1;
/* WATER-WALKING-DEEP-CAST-NOT-REFUSED-68 (v0.0.70): the game's own line for a Water Walking that cannot land (GMST
 * sMagicInvalidEffect), from gfx/hud-settings.txt as the builder writes it (tools/prepare_icons.py hud_settings, the
 * way aw_icons.c reads sSkillHandtohand), read once; data built before it lacks the line: Morrowind.esm's own text. */
static unsigned long water_walk_casts_refused;
static unsigned long absorbed_effects;   /* SPELL-ABSORPTION-NOT-IN-ENGINE-72: dbg cast resist prints it */
static unsigned long reflected_effects,reflected_back;   /* SPELL-EFFECTS-57: the effects a Reflect sent back, landed */
static unsigned long wear_points,wear_broken,wear_none;   /* SPELL-EFFECTS-57: a Disintegrate's points, pieces broken */
/* SPELL-EFFECTS-57: Commands that landed and held, landed below the target's level (or no follow could start), were
 * not valid there; the commanded followers themselves are aw_ambient.c's (declared here, not in aw_ambient.h: the
 * builder's tools read that header) */
static unsigned long commands_held,commands_below,commands_invalid;
int AW_AmbientCommandStart(edict_t *e,edict_t *by);
edict_t *AW_AmbientCommandedBy(edict_t *e);
void AW_AmbientCommandCounts(unsigned long out[4]);
extern edict_t *(*aw_ambient_commander)(edict_t *e);
static unsigned long dispels,dispelled_effects;   /* MAGIC-DISPEL-NO-EFFECT-72: the same */
static unsigned long recasts_renewed;   /* MAGIC-STAT-EFFECTS-IN-RULES-72: the same */
static unsigned long parts_converted;   /* PLAYER-FORTIFY-END-AS-DAMAGE-61: the same (player_parts_loaded) */
static unsigned long disease_lists,disease_rolls,diseases_caught;   /* COMBAT-BLOW-PASSES-NO-DISEASE-69: the same */
static const char *invalid_effect_text(void){
    static char text[128];static int loaded;FILE *f=NULL;char file[512],*p;int n,i;
    if(!loaded){
        loaded=1;n=COM_FOpenFile("gfx/hud-settings.txt",&f);
        if(f){
            if(n>0 && n<(int)sizeof(file) && fread(file,1,n,f)==(size_t)n){
                file[n]=0;
                if((p=strstr(file,"sMagicInvalidEffect "))){
                    p+=20;for(i=0;i<(int)sizeof(text)-1 && p[i] && p[i]!='\n' && p[i]!='\r';i++)text[i]=p[i];
                    text[i]=0;
                }
            }
            fclose(f);
        }
    }
    return text[0]?text:"You cannot cast this effect right now.";
}
static float sun_share_now(uint32_t owner);   /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70, below */
static edict_t *regen_edict(uint32_t ref,int may_walk);   /* OWN-LIST-REGEN-NOT-ACTING-70, below */
static unsigned long regen_ticks,regen_fights,regen_records;
/* dbg cast resist (aw_cast.c): the resistance the last landed effect met and the counts */
void AW_MwscriptResistReport(void){
    Con_Printf("Resistance: %lu resistible effects landed on, %lu resisted in full, %lu reduced; last effect %d at %.0f %%\n",
               resists_seen,resists_full,resists_part,last_resist_effect,(double)last_resist);
    Con_Printf("Water Walking: %lu casts could not land (too deep, or no room up to the surface)\n",water_walk_casts_refused);
    Con_Printf("Spell Absorption: %lu effects absorbed\n",absorbed_effects);   /* SPELL-ABSORPTION-NOT-IN-ENGINE-72 */
    Con_Printf("Reflect: %lu effects sent back, %lu of them landed on their casters\n",reflected_effects,reflected_back);   /* SPELL-EFFECTS-57 */
    Con_Printf("Disintegrate: %lu condition points taken off worn gear, %lu pieces broken, %lu steps found nothing to wear\n",
               wear_points,wear_broken,wear_none);   /* SPELL-EFFECTS-57 */
    {unsigned long c[4];AW_AmbientCommandCounts(c);   /* SPELL-EFFECTS-57 */
     Con_Printf("Command: %lu landed and held, %lu landed below the level, %lu not valid there; followers: %lu started, "
                "%lu ended, %lu gave way to another package, %lu refused (8 at once)\n",commands_held,commands_below,
                commands_invalid,c[0],c[1],c[2],c[3]);}
    {unsigned long g[2];AW_EffectsCasterCounts(g);   /* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72 */
     Con_Printf("Absorb: %lu gains to the caster, %lu ended by the caster's death\n",g[0],g[1]);}
    Con_Printf("Dispel: %lu landed, %lu effects of spells taken away\n",dispels,dispelled_effects);   /* MAGIC-DISPEL-NO-EFFECT-72 */
    /* MAGIC-STAT-EFFECTS-IN-RULES-72: a spell or an item recast on the same one by the same caster renewed, not doubled */
    Con_Printf("Recast: %lu spells or items renewed on their target (their earlier effects ended)\n",recasts_renewed);
    /* PLAYER-FORTIFY-END-AS-DAMAGE-61: the player's modifier and damage, apart (aw_effects.h AW_EffectsPlayerDamage) */
    {int i,n=0;
     Con_Printf("Player damage (what a Restore gives back), by number:");
     for(i=0;i<8;i++)if(aw_character.damage[i]){Con_Printf(" attribute %d %d",i,aw_character.damage[i]);n++;}
     for(i=0;i<27;i++)if(aw_character.skill_damage[i]){Con_Printf(" skill %d %d",i,aw_character.skill_damage[i]);n++;}
     Con_Printf("%s; %lu older saves' attributes taken apart at their load\n",n?"":" none",parts_converted);}
    /* COMBAT-BLOW-PASSES-NO-DISEASE-69 (dbg combat counts the blows that made a contact) */
    Con_Printf("Diseases by a blow: %lu carriers' lists read, %lu rolls, %lu caught\n",disease_lists,disease_rolls,diseases_caught);
    {unsigned long c[2],s[3],w[2],g[2];AW_CastScriptedCounts(c);AW_SpellStoreCounts(s);
     AW_SpellStoreSpawnCounts(g);AW_SpellStoreCorprusCounts(w);
     Con_Printf("Scripts' casts by an actor or an object: %lu, their bolts %lu; always-active spells applied %lu, undone %lu,"
                " effects refused %lu\n",c[0],c[1],s[0],s[1],s[2]);
     /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: the game data's own lists at the spawn, Corprus, the sun */
     Con_Printf("Own lists: %lu records made, %lu of their spells acting; Corprus: %d kept, %lu worsenings, %lu not kept;"
                " the sun's share now %.2f\n",g[0],g[1],AW_SpellStoreCorprusCount(),w[0],w[1],(double)sun_share_now(0));
     /* SPELL-EFFECTS-57: the Corprus spells a Cure Corprus Disease took the effects of (each stays in its list) */
     Con_Printf("Cure Corprus Disease: %lu Corprus spells cured, kept in their lists with nothing of them acting\n",
                AW_SpellStoreCorprusCured());}
    /* OWN-LIST-REGEN-NOT-ACTING-70: the kept regenerations, how often they acted, and each loaded one's health now */
    {unsigned long r[3];uint32_t owners[AW_SPELLSTORE_REGEN];float rate[3];int n,i,shown=0;
     AW_SpellStoreRegenCounts(r);n=AW_SpellStoreRegenOwners(owners,AW_SPELLSTORE_REGEN);
     Con_Printf("Own lists' regenerations: %lu actors kept (%lu not kept: the table full; %lu found again at the last load);"
                " %lu seconds ticked, %lu times on a fight's sheet, %lu on a record\n",r[0],r[1],r[2],regen_ticks,regen_fights,
                regen_records);
     for(i=0;i<n && shown<8;i++){
         aw_actor_t *a=AW_ActorGet(owners[i],AW_ACTOR_NONE,0);edict_t *e=regen_edict(owners[i],0);float health;int fight;
         if(!a || !e || !AW_SpellStoreRegenRate(owners[i],rate))continue;
         fight=AW_CombatSlotState(e,NULL);health=AW_ActorHealth(e);   /* its fight's, else its record's */
         Con_Printf("  %lu %s: health %.1f/%.0f%s, a second: health %.1f magicka %.1f fatigue %.1f\n",(unsigned long)owners[i],
                    e->v.netname?pr_strings+e->v.netname:"?",(double)health,(double)a->dyn_base[0],
                    fight==1?" (its fight)":fight==2?" (dead)":"",(double)rate[0],(double)rate[1],(double)rate[2]);
         shown++;
     }}
}
/* SPELL-ABSORPTION-NOT-IN-ENGINE-72, SPELL-EFFECTS-57 (aw_cast.h AW_CastProtection): the Spell Absorption and the
 * Reflect A (reference WHO) carries, each one rolled on its own as OpenMW 0.53 applyProtections 340-362 rolls each
 * active effect in the order of the actor's active spells: first its always-active spells' sums (an ability: The
 * Atronach's Wombburn, Almalexia's Shield; OpenMW puts an ability among the active spells at the actor's first update,
 * before what is cast on it later), then its active effects' (a cast, a potion, a worn item) magnitudes. How many, and
 * each one's kind in KIND. */
static int absorb_roll(void){return AW_Roll(100);}   /* Misc::Rng::roll0to99 */
/* MAGIC-DISPEL-NO-EFFECT-72 (aw_effects.h AW_EffectsDispel): a spell row of the plain kind (ESM::Spell::ST_Spell) */
static int plain_spell(int source){int type=-1;return AW_ActorSpellInfo(source,&type,NULL,0,NULL) && type==AW_SPELL_TYPE_SPELL;}
#define PROTECTIONS 12
static int protection_chances(const aw_actor_t *a,uint32_t who,float *out,unsigned char *kind,int max){
    aw_effect_info_t fx[AW_EFFECTS_PLAYER];int i,n=AW_EffectsList(who,fx,AW_EFFECTS_PLAYER),k=0;float passive;
    passive=AW_ActorPassiveMagnitude(a,AW_EFFECT_SPELL_ABSORPTION);
    if(passive>0 && k<max){out[k]=passive;kind[k++]=AW_PROTECT_ABSORB;}
    passive=AW_ActorPassiveMagnitude(a,AW_EFFECT_REFLECT);
    if(passive>0 && k<max){out[k]=passive;kind[k++]=AW_PROTECT_REFLECT;}
    for(i=0;i<n && k<max;i++){
        if(!(fx[i].magnitude>0))continue;
        if(fx[i].effect==AW_EFFECT_SPELL_ABSORPTION){out[k]=fx[i].magnitude;kind[k++]=AW_PROTECT_ABSORB;}
        else if(fx[i].effect==AW_EFFECT_REFLECT){out[k]=fx[i].magnitude;kind[k++]=AW_PROTECT_REFLECT;}
    }
    return k;
}
/* SPELL-EFFECTS-57: a landing of effects a Reflect sent back (OpenMW activespells.cpp 419-432 applies them with
 * ignoreReflect and ignoreSpellAbsorption): no protection is rolled again, so nothing goes back and forth; the effects
 * sent back, copied for that landing (the landing that collects them never runs inside it) */
static int reflecting;
#define REFLECTED_MAX 16
static aw_spell_effect_t reflected_e[REFLECTED_MAX];static aw_mgef_t reflected_m[REFLECTED_MAX];
int AW_MwscriptLand(edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source){
    return AW_MwscriptLandCost(target,e,m,n,range,source,-1);   /* the cost of SOURCE's row, read when it is needed */
}
int AW_MwscriptLandCost(edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source,int cost){
    return AW_MwscriptLandFrom(NULL,target,e,m,n,range,source,cost);   /* a caster this landing does not know */
}
/* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72 (aw_effects.h AW_EffectsLandBy): the caster of a landing by its reference (the
 * player's, an actor's by its aw_ref, AW_EFFECT_NO_CASTER for none or an object: OpenMW gives the caster's half only to
 * an actor), its record made now when it has none (the gain needs it; AW_ActorGet in the hook makes none), its edict kept
 * to find its fight */
static uint32_t caster_ref_of(edict_t *caster){
    aw_actor_t *a;
    if(!caster || caster->free)return AW_EFFECT_NO_CASTER;
    if(caster==sv_player)return AW_ACTOR_PLAYER_REF;
    if(!(a=record_of_edict(caster)) || !a->reference)return AW_EFFECT_NO_CASTER;   /* an object: no stats to gain */
    fx_edict_keep(a->reference,caster);
    return a->reference;
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: the readout's words for an effect: the game's word, else its number */
static const char *effect_word(const aw_mgef_t *m,int effect,char *out,int size){
    if(m->name[0])Q_strcpy_bounded(out,m->name,size);
    else Q_snprintf(out,size,"effect %d",effect);
    return out;
}
static int is_actor(const edict_t *e);
/* ACTOR-HEALTH-STATES-74, MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74: what a spell's effects changed on the record A of E (its
 * magicka, its fatigue, a maximum, its health) onto the live sheet of a fight E is in, as the landing and each effect's
 * step leave it. The frame's store (actors_from_fights) writes the sheet onto the record, so a change left on the record
 * alone was undone the next frame: an effect that acts each second (Damage, Absorb Magicka) took nothing from a fighter,
 * and a Drain's end never gave back what it took. A dead sheet or record is left (its death went by its fight). */
static void record_onto_sheet(edict_t *e,const aw_actor_t *a){
    aw_fighter_t *f=e && a?(aw_fighter_t *)AW_CombatFighter(e):NULL;   /* the live sheet, as fighter_of gives it */
    if(f && !f->dead && !(a->flags&AWL_DEAD))AW_ActorRecordToSheet(a,f);
}
static void summon_hit_attempt(edict_t *attacker,edict_t *victim);   /* with the summoned creatures, below */
void AW_CombatHitAttempt(edict_t *a,edict_t *v);   /* aw_combat.c (not in aw_combat.h: the CHIM world stage keys it) */
int AW_MwscriptLandFrom(edict_t *caster,edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,
                        int source,int cost){
    aw_actor_t *a;int i,k=0,harmful=0,on_player=!target || target==sv_player,chances=-1,nr=0;float health,chance[PROTECTIONS];
    unsigned char kinds[PROTECTIONS],sent[REFLECTED_MAX];
    uint32_t by=caster_ref_of(caster);
    /* SPELL-EFFECTS-57 (OpenMW 0.53 spelleffects.cpp applyProtections 330 and its onHit 367: target != caster): the one
     * it lands on is its caster itself (a caster's own Self effects; for a caster this landing does not know, the Self
     * range says so). Only on another are Reflect and Spell Absorption rolled and a harmful effect a hit attempt; a
     * Reflect needs a caster to send the effect back to (an object casting takes it and nothing comes of it). */
    int own=caster && !caster->free?caster==(on_player?sv_player:target):range==AW_RANGE_SELF,
        protect=!own && !reflecting,can_reflect=caster && !caster->free;
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: an actor's spell on the player (its cast, its bolt, its weapon's enchantment; not
     * the player's own, not a trap's) said by effect while the combat readout is on (its cast's outcome: aw_combat.c
     * cast_release); before, the debug log's summary line alone */
    int tell=on_player && by!=AW_ACTOR_PLAYER_REF && by!=AW_EFFECT_NO_CASTER && Cvar_VariableValue("aw_combat_readout")!=0,
        in_range=0;
    char caster_words[48],spell_words[40],effect_words[40];
    a=on_player?player_record():record_of_edict(target);
    if(!a)return -1;
    if(!on_player){
        /* dead: its record's mark, or its edict's (a fight's body, a body placed dead: NPC-STRIP-ALL-72) */
        if((a->flags&AWL_DEAD) || AW_ActorIsDead(target))return 0;
        AW_ActorSheetSync(target);   /* the fight's values are the live ones (ACTOR-HEALTH-STATES-74) */
    }
    health=a->dyn_cur[0];
    /* MAGIC-STAT-EFFECTS-IN-RULES-72 (aw_effects.h AW_EffectsRecast; OpenMW 0.53 activespells.cpp addToSpells 484-503):
     * a spell or an item's enchantment cast again on the same one by the same caster renews it, never doubles it: the
     * effects still active from the last cast end before these land; a potion's stack (AW_EFFECT_SOURCE_ITEM) */
    if(!AW_EffectsStacks(source)){
        int fx_effect[16],fx_arg[16],m_n=0;
        for(i=0;i<n && m_n<16;i++)if(e[i].range==range){
            fx_effect[m_n]=e[i].effect;fx_arg[m_n]=e[i].attribute>=0?e[i].attribute:e[i].skill>=0?e[i].skill:-1;m_n++;}
        if(m_n && AW_EffectsRecast(a,source,by,fx_effect,fx_arg,m_n)>0)recasts_renewed++;
    }
    if(tell){
        Q_strcpy_bounded(caster_words,caster && !caster->free && caster->v.netname?pr_strings+caster->v.netname:
                         "something",sizeof(caster_words));
        if(source<0 || source>=AW_EFFECT_SOURCE_ITEM ||
           !AW_ActorSpellInfo(source,NULL,spell_words,sizeof(spell_words),NULL) || !spell_words[0])
            Q_strcpy_bounded(spell_words,source>=AW_EFFECT_SOURCE_ITEM?"enchantment":"spell",sizeof(spell_words));
    }
    for(i=0;i<n;i++){
        float mag,resisted=0;int arg;
        if(e[i].range!=range)continue;
        in_range++;
        /* SPELL-ABSORPTION-NOT-IN-ENGINE-72 (OpenMW 0.53 spelleffects.cpp applyProtections 330-363, absorbSpell 304-320):
         * an effect of a cast spell, scroll or item on someone other than its caster (never the caster's own Self
         * effects) may be absorbed by the target's Spell Absorption, each effect on its own, before its resistance: it
         * does not land and the target's magicka rises by the spell's cost (up to its maximum). SPELL-EFFECTS-57: or
         * sent back by its Reflect, rolled in the same turn (aw_cast.h AW_CastProtection): it does not land here and
         * lands on its caster after this landing, below. */
        if(protect){
            int got;
            if(chances<0)chances=protection_chances(a,on_player?AW_ACTOR_PLAYER_REF:a->reference,chance,kinds,PROTECTIONS);
            got=chances>0?AW_CastProtection(chance,kinds,chances,can_reflect && !AW_CastUnreflectable(e[i].effect),1,
                                            absorb_roll):AW_PROTECT_NONE;
            if(got==AW_PROTECT_REFLECT){
                if(nr<REFLECTED_MAX)sent[nr++]=(unsigned char)i;
                reflected_effects++;
                if(tell)Con_Printf("Combat: %s's %s on you: %s reflected back\n",caster_words,spell_words,
                                   effect_word(&m[i],e[i].effect,effect_words,sizeof(effect_words)));
                Con_DPrintf("Spell: effect %d reflected by %s\n",e[i].effect,on_player?"you":"the target");
                continue;
            }
            if(got==AW_PROTECT_ABSORB){
                /* calcSpellCost of the spell's row; 0 for a source that is none (OpenMW: no spell, no enchantment) */
                if(cost<0 && (source<0 || source>=AW_EFFECT_SOURCE_ITEM || !AW_ActorSpellInfo(source,NULL,NULL,0,&cost)))cost=0;
                a->dyn_cur[1]=AW_CastRaiseCurrent(a->dyn_cur[1],a->dyn_base[1],(float)(cost>0?cost:0));
                absorbed_effects++;
                if(tell)Con_Printf("Combat: %s's %s on you: %s absorbed (your magicka +%d)\n",caster_words,spell_words,
                                   effect_word(&m[i],e[i].effect,effect_words,sizeof(effect_words)),cost);
                Con_DPrintf("Spell: effect %d absorbed by %s, magicka +%d\n",e[i].effect,on_player?"you":"the target",cost);
                continue;
            }
        }
        if((m[i].flags&AW_MGEF_HARMFUL) || AW_EffectHarmful(e[i].effect))harmful=1;
        /* SPELL-EFFECTS-57 (the game setting "classic reflected absorb spells behavior", on by default; OpenMW 0.53
         * activespells.cpp 430 lands it with the caster as its own caster, spelleffects.cpp 872-930 then takes from and
         * gives to the same one): an Absorb sent back has no practical effect on its caster; its hit shows */
        if(reflecting && AW_EffectAbsorb(e[i].effect)){
            k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,AW_CastDuration(&e[i],&m[i]));
            continue;
        }
        if(e[i].effect==69 || e[i].effect==70 || e[i].effect==100){   /* Cure Common / Blight Disease, Remove Curse: */
            if(AW_SpellStoreRemoveType(a,e[i].effect==69?3:e[i].effect==70?2:4)>0){k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);}   /* those spells go, undone */
            continue;
        }
        /* MWSCRIPT-CAST-PARTIAL-68 (v0.0.70; OpenMW 0.53 spelleffects.cpp 454-459): Cure Poison and Cure Paralyzation end
         * the Poison and Paralyze effects on the target (the shrines' Cure Poison) */
        if(e[i].effect==72 || e[i].effect==73){
            if(AW_EffectsEnd(a,a->reference,e[i].effect==72?AW_EFFECT_POISON:AW_EFFECT_PARALYZE)>0){k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);}
            continue;
        }
        /* SPELL-EFFECTS-57 (OpenMW 0.53 spelleffects.cpp 451-453, purgeEffect of the Corprus effect; aw_spellstore.h
         * AW_SpellStoreCureCorprus): Cure Corprus Disease takes away what every Corprus of the target's list does (its
         * drains come back, its worsening ends) and leaves the spell in the list, as the original does; a cast spell's
         * Corprus effect ends with it. Its hit shows and sounds as it lands, cured or not (applyMagicEffect 1351-1358
         * plays it at the first landing), Restoration's hit by its record. No magnitude, no resistance. */
        if(e[i].effect==AW_EFFECT_CURE_CORPRUS){
            int cured=AW_SpellStoreCureCorprus(a),ended=AW_EffectsEnd(a,a->reference,AW_EFFECT_CORPRUS);
            k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);
            Con_DPrintf("Spell: Cure Corprus Disease on %s: %d Corprus spells cured (kept in the list), %d cast effects ended\n",
                        on_player?"you":"the target",cured,ended);
            continue;
        }
        /* WATER-WALKING-DEEP-CAST-NOT-REFUSED-68: Water Walking on a target too deep under the water or with no room up
         * to its surface does not land, and the player is told (OpenMW 0.53 spelleffects.cpp 985-997; aw_walk.c
         * AW_WaterWalkCastable has the rule); the spell's other effects land as before */
        if(e[i].effect==AW_EFFECT_WATER_WALKING && !AW_WaterWalkCastable(on_player?sv_player:target)){
            water_walk_casts_refused++;
            Con_DPrintf("Spell: Water Walking cannot land on %s here (too deep, or no room up to the surface)\n",
                        on_player?"you":"the target");
            if(on_player)AW_MsgBoxShow(invalid_effect_text(),NULL,0);
            continue;
        }
        /* ENCHANTING-61: Soultrap on a person (the player too) or a creature without a soul does not land, and its caster,
         * when the player, is told (OpenMW 0.53 spelleffects.cpp 621-629; aw_soulgem.c) */
        if(e[i].effect==AW_EFFECT_SOULTRAP && AW_SoulGemTrapInvalid(on_player?NULL:a,by==AW_ACTOR_PLAYER_REF))continue;
        /* MARK-RECALL-73 (OpenMW 0.53 spelleffects.cpp 503-536 and 1351-1358; aw_spellmark.h): Mark and Recall act on
         * the player alone. The effect's hit look first, on whoever it landed on (its own: the records of effects 60 and
         * 61 name no sound or look, so the Mysticism school's "mysticism hit"), then the mark kept or the player taken
         * there; while a script disables teleporting neither acts, and the player who cast it is told (a caster this
         * landing does not know, on the player: his own cast, scroll, item or potion). No magnitude, no resistance. */
        if(e[i].effect==AW_EFFECT_MARK || e[i].effect==AW_EFFECT_RECALL){
            AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);
            if(AW_SpellMarkLand(e[i].effect,on_player,caster==sv_player || (!caster && on_player)))k++;
            continue;
        }
        /* DIVINE-ALMSIVI-INTERVENTION-74 (OpenMW 0.53 spelleffects.cpp 476-502; aw_intervention.h): Divine and Almsivi
         * Intervention act on the player alone, as Recall does: the hit look first (their records name no sound or
         * look of their own either: the Mysticism school's), then the player taken to the nearest Imperial shrine or
         * Tribunal Temple marker by the original's rule; refused, and the player who cast it told, while a script
         * disables teleporting. No magnitude, no resistance. */
        if(e[i].effect==AW_EFFECT_DIVINE_INTERVENTION || e[i].effect==AW_EFFECT_ALMSIVI_INTERVENTION){
            AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);
            if(AW_SpellInterventionLand(e[i].effect,on_player,caster==sv_player || (!caster && on_player)))k++;
            continue;
        }
        mag=m[i].flags&AW_MGEF_NO_MAGNITUDE?1:AW_CastMagnitude(e[i].magnitude_min,e[i].magnitude_max,(float)AW_Roll(32768)/32768.0f);
        /* MAGIC-DISPEL-NO-EFFECT-72 (OpenMW 0.53 spelleffects.cpp 460-475): Dispel acts once as it lands: the target's
         * temporary spells of the plain kind go whole, each rolled once below its magnitude (aw_effects.h
         * AW_EffectsDispel); no resistance takes a share of it (getEffectResistanceAttribute names none for it). The
         * spell it came with is on the list too: when that one goes, its effects already landed go with it and the
         * ones after the Dispel never land (activespells.cpp initParams 471-481, updateActiveSpell 415-417). */
        if(e[i].effect==AW_EFFECT_DISPEL){
            int self_gone=0,gone=AW_EffectsDispel(a,mag,source,absorb_roll,plain_spell,&self_gone);
            dispels++;dispelled_effects+=(unsigned long)gone;k++;
            Con_DPrintf("Spell: Dispel %.0f on %s took away %d effects of spells%s\n",(double)mag,on_player?"you":"the target",
                        gone,self_gone?", its own spell with them":"");
            AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);
            if(self_gone)break;
            continue;
        }
        /* SPELL-EFFECTS-57 (OpenMW 0.53 spelleffects.cpp 537-548; aw_cast.h AW_CastCommandRule, aw_ambient.c "Command"):
         * Command Creature and Command Humanoid land only where they are valid (cast by a person or a creature, the
         * player among them, on another of the effect's kind: never on the player); one whose magnitude reaches the
         * target's level makes it follow its caster while a Command holds, its own package waiting under it, and its
         * fight stops (aisequence.cpp stack 391-406). No resistance takes a share (none is named for it); its hit
         * shows as it lands (the records name no sound or look of their own for the hit: the Conjuration school's). */
        if(e[i].effect==AW_EFFECT_COMMAND_CREATURE || e[i].effect==AW_EFFECT_COMMAND_HUMANOID){
            int got=AW_CastCommandRule(e[i].effect,caster && !caster->free && (caster==sv_player || is_actor(caster)),
                                   on_player,a->kind==0,mag,a->level);
            if(got<0){
                commands_invalid++;
                Con_DPrintf("Spell: effect %d is not valid on %s (no person or creature cast it, or not its kind)\n",
                            e[i].effect,on_player?"you":"the target");
                continue;
            }
            if(!AW_EffectsLandBy(a,e[i].effect,AW_EFFECT_NO_ARG,mag,AW_CastDuration(&e[i],&m[i]),source,by))continue;
            k++;AW_MagicHitLook(target,e[i].effect,AW_CastDuration(&e[i],&m[i]));
            if(got>0 && AW_AmbientCommandStart(target,caster)){
                commands_held++;
                if(a->flags&AWL_COMBAT)AW_ActorOrder(a,0);   /* its kept fight order goes too, as a Calm's */
                if(AW_CombatActorState(target)==1)AW_CombatActorEnd(target);
                Con_DPrintf("Spell: Command %.0f holds the target (level %d): it follows its caster\n",(double)mag,a->level);
            }else commands_below++;
            continue;
        }
        {   /* RACE-RESIST-NOT-ON-SPELL-DAMAGE-64 (OpenMW 0.53 spellresistance.cpp getEffectMultiplier): the target's
             * resist, shield and weakness (active effects and the always-on abilities of its race, birthsign and
             * list) and its Willpower / Luck roll take their share; the caster's chance counts as 100 (a trap, or a
             * caster this landing does not know). A full resistance: the effect does not land. */
            int rs,wk,sh;
            if(AW_CastResistEffects(e[i].effect,&rs,&wk,&sh)){
                uint32_t who=on_player?AW_ACTOR_PLAYER_REF:a->reference;float attr,fat,resist;
                attr=AW_EffectsMagnitude(who,rs,AW_EFFECT_NO_ARG)+AW_ActorPassiveMagnitude(a,rs);
                if(sh>=0)attr+=AW_EffectsMagnitude(who,sh,AW_EFFECT_NO_ARG)+AW_ActorPassiveMagnitude(a,sh);
                if(wk>=0)attr-=AW_EffectsMagnitude(who,wk,AW_EFFECT_NO_ARG)+AW_ActorPassiveMagnitude(a,wk);
                fat=AW_CastFatigueTerm(1.25f,0.5f,a->dyn_cur[2],a->dyn_base[2]);
                resist=AW_CastResistance(attr,AW_ActorStat(a,AWA_ATTRIBUTE+2),AW_ActorStat(a,AWA_ATTRIBUTE+7),fat,100.0f,
                                         (float)AW_Roll(10001)/100.0f,(m[i].flags&AW_MGEF_NO_MAGNITUDE)!=0);
                resists_seen++;
                if(resist>=100.0f){resists_full++;
                    if(tell)Con_Printf("Combat: %s's %s on you: %s resisted in full (%.0f %%)\n",caster_words,
                                       spell_words,effect_word(&m[i],e[i].effect,effect_words,sizeof(effect_words)),
                                       (double)resist);
                    Con_DPrintf("Spell: effect %d resisted in full (resistance %.0f %%)\n",e[i].effect,(double)resist);continue;}
                if(resist!=0.0f){mag*=1.0f-resist/100.0f;resists_part++;}
                last_resist=resist;last_resist_effect=e[i].effect;resisted=resist;
            }
        }
        arg=e[i].attribute>=0?e[i].attribute:e[i].skill>=0?e[i].skill:AW_EFFECT_NO_ARG;
        /* POISON-HIT-VISUAL-69: each effect that lands shows its own hit on the one it landed on, whatever brought it
         * (OpenMW 0.53 spelleffects.cpp 1351-1358: playEffects as an effect first lands); aw_magic.c leaves out a hit
         * the cast's own look already shows */
        if(AW_EffectsLandBy(a,e[i].effect,arg,mag,AW_CastDuration(&e[i],&m[i]),source,by)){
            k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,AW_CastDuration(&e[i],&m[i]));
            if(tell)Con_Printf("Combat: %s's %s on you: %s lands, magnitude %.1f for %.0f s (resisted %.0f %%)\n",
                               caster_words,spell_words,effect_word(&m[i],e[i].effect,effect_words,sizeof(effect_words)),
                               (double)mag,
                               (double)AW_CastDuration(&e[i],&m[i]),(double)resisted);
        }
    }
    Con_DPrintf("Spell: %d of %d effects (range %d) landed on %s, health %.1f -> %.1f\n",k,n,range,
                on_player?"you":(target->v.netname?pr_strings+target->v.netname:"an actor"),health,a->dyn_cur[0]);
    if(tell)Con_Printf("Combat: %s's %s on you: %d of %d effects landed, health %.1f -> %.1f\n",caster_words,spell_words,
                       k,in_range,
                       (double)health,(double)a->dyn_cur[0]);
    /* SUMMONED-CREATURES-62: a harmful effect is its caster's hit attempt on the one it landed on (OpenMW 0.53
     * spelleffects.cpp 365-368, onHit; a caster this landing does not know is the player's, as below); never on the
     * caster itself (367: target != caster; SPELL-EFFECTS-57: its own effects a Reflect sent back) */
    if(harmful && !own)summon_hit_attempt(caster?caster:sv_player,on_player?sv_player:target);
    /* DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75: and the fight's: an actor's harmful spell is its hit attempt on the one it landed
     * on, so a fighter that cannot fight the player after its spells reached him flees and comes back, as after a blow,
     * and its fight does not end (aw_combat.c fight_check); the player's own counts in AW_CombatSpellHit */
    if(harmful && !own && caster && caster!=sv_player && !caster->free)AW_CombatHitAttempt(caster,on_player?sv_player:target);
    if(on_player)player_store(a);
    else{
        fx_edict_keep(a->reference,target);
        /* ENCHANTING-61: the fight's "harmful" is the player's attack (the fight with him, the assault, OnPCHitMe, the
         * kill's crime): an actor's own harmful landing (its spell, its weapon's or its round's enchantment) on another
         * actor is none of those; the health change and the death go through all the same. A caster this landing does
         * not know stays the player's, as before. Such a death of an actor in no fight lies down as a script's does
         * (script_death: the body a fight leaves). */
        if(harmful || a->dyn_cur[0]!=health){
            int by_player=!caster || caster==sv_player;
            if(!AW_CombatSpellHit(target,a->dyn_cur[0],harmful && by_player) && !by_player &&
               AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0]) && !(a->flags&AWL_DEAD) && is_actor(target))
                AW_CombatTestEngage(target,1);
        }
        /* ACTOR-HEALTH-STATES-74: what the effects changed on its record (its fatigue, its magicka, a maximum) reaches
         * the sheet of a fight it is in; the sheet is stored onto the record every frame of the fight, and before it
         * held its own values over the effects' */
        record_onto_sheet(target,a);
        /* the death first, then its spells go: a Soultrap on it is still there when its death is reported (ENCHANTING-61,
         * OpenMW 0.53 actors.cpp 1831-1833 soulTrap before 1847 clears the spells) */
        if(AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0])){if(!(a->flags&AWL_DEAD))AW_ActorKill(a);AW_EffectsForget(a->reference);}
    }
    AW_MwvmStateChanged();
    /* SPELL-EFFECTS-57 (OpenMW 0.53 activespells.cpp 389-397 and 419-432): the effects the target's Reflect sent back
     * land on their caster after this landing, as one spell of the same source: each with its own magnitude range (rolled
     * again) and duration, the caster's resistances; no Reflect or Spell Absorption is rolled on them (ignoreReflect,
     * ignoreSpellAbsorption) and they are no hit attempt (the caster is its own target). Each landed effect shows and
     * sounds its own hit on the caster, as any landing. The model of VFX_Reflect on the reflecting one is not drawn
     * (not in the looks table). */
    if(nr>0 && caster && !caster->free){
        int j,back;
        for(j=0;j<nr;j++){reflected_e[j]=e[sent[j]];reflected_m[j]=m[sent[j]];}
        reflecting=1;
        back=AW_MwscriptLandFrom(caster,caster==sv_player?NULL:caster,reflected_e,reflected_m,nr,range,source,cost);
        reflecting=0;
        if(back>0)reflected_back+=(unsigned long)back;
        Con_DPrintf("Spell: %d effects reflected back onto their caster, %d landed\n",nr,back>0?back:0);
    }
    return k;
}
#ifdef AW_COMBAT_EFFECT_MAGNITUDE
/* RESIST-NORMAL-WEAPONS-61 (aw_combat.h aw_combat_effect_magnitude): the summed magnitude of EFFECT on the actor of
 * edict E now (the player's or an NPC's or creature's by its reference): its active effects (cast spells, worn items)
 * plus, since v0.0.62, the always-active spells of its list (AW_ActorPassiveMagnitude: the "immune to normal weapons"
 * ability of 68 creatures and 1 NPC of the masters, the vampires' 50 %, Almalexia's shield). The list part reads the
 * actor's spells from disk, so it is kept. AMBIENT-SOUND-READ-IN-FRAME-68 (v0.0.68): kept per ACTOR, not per answer
 * (aw_actorstate.c AW_ActorPassiveKept: one read of the list answers every effect; 24 actors). The 8 answers kept
 * before were fewer than one blow asks (about seven effects of each of the two fighters, HIT-CHANCE-CHECK-62), so
 * every blow of a fight read the lists again: 50 to 220 ms of disk wait a blow in the v0.0.68-dev9 session. Read
 * again when the list changes or a game loads; a fight's start reads its fighters' lists (aw_combat.c), so no blow
 * does. */
static float passive_of(const aw_actor_t *a,uint32_t ref,int effect){
    if(!a)return 0;
    return AW_ActorPassiveKept(a,ref,effect,AW_EffectsGeneration()+creation_generation);   /* either changes: read again */
}
static float effect_magnitude_of(edict_t *e,int effect){
    uint32_t ref;
    if(!e)return 0;
    if(e==sv_player)
        return AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,effect,AW_EFFECT_NO_ARG)+passive_of(player_record(),AW_ACTOR_PLAYER_REF,effect);
    ref=ref_of_edict(e);
    if(!ref)return 0;
    return AW_EffectsMagnitude(ref,effect,AW_EFFECT_NO_ARG)+passive_of(record_of_edict(e),ref,effect);
}
/* SPELL-EFFECTS-57 (aw_crime.c aw_crime_vampire; OpenMW 0.53 mechanicsmanagerimp.cpp canCommitCrimeAgainst 1567): E is a
 * vampire while a Vampirism (133) magnitude is on it, from its active effects or its always-active spells (the masters'
 * Vampire Sun Damage ability, the vampire's dust eaten) */
static int crime_vampire(edict_t *e){return effect_magnitude_of(e,133)>0;}
#endif
/* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 (aw_combat.h AW_CombatAiEffects): the Fight and Flee effects on A now, its Fight and Flee
 * changes in MOD, the flags AW_AI_FX_*. The player has none (modifyAiSetting 59). From the effect pool: a cast, a
 * scroll, a weapon's strike, a worn item; no always-active spell of the masters carries one of these effects
 * (docs/MAGIC_EFFECTS.md, their sources), so no spell list is read: no file read on the aggro checks. One scan of the
 * pool for an actor that carries no effect; the creature's record only for a Turn Undead (its type). */
static unsigned long calm_stops,calm_joins,calm_orders;
extern int (*aw_combat_ai_effects)(struct edict_s *e,int mod[2]);   /* aw_combat.c (a hook kept out of aw_combat.h) */
static int ai_effects_of(const aw_actor_t *a,int mod[2]){
    float m[AW_AI_FX_COUNT];uint32_t r;aw_actor_base_t b;int undead=0;
    mod[0]=mod[1]=0;
    if(!a || !(r=a->reference) || r==AW_ACTOR_PLAYER_REF || !AW_EffectsCountOn(r))return 0;
    m[AW_AI_FX_CALM_HUMANOID]=AW_EffectsMagnitude(r,AW_EFFECT_CALM_HUMANOID,AW_EFFECT_NO_ARG);
    m[AW_AI_FX_CALM_CREATURE]=AW_EffectsMagnitude(r,AW_EFFECT_CALM_CREATURE,AW_EFFECT_NO_ARG);
    m[AW_AI_FX_FRENZY_HUMANOID]=AW_EffectsMagnitude(r,AW_EFFECT_FRENZY_HUMANOID,AW_EFFECT_NO_ARG);
    m[AW_AI_FX_FRENZY_CREATURE]=AW_EffectsMagnitude(r,AW_EFFECT_FRENZY_CREATURE,AW_EFFECT_NO_ARG);
    m[AW_AI_FX_DEMORALIZE_HUMANOID]=AW_EffectsMagnitude(r,AW_EFFECT_DEMORALIZE_HUMANOID,AW_EFFECT_NO_ARG);
    m[AW_AI_FX_DEMORALIZE_CREATURE]=AW_EffectsMagnitude(r,AW_EFFECT_DEMORALIZE_CREATURE,AW_EFFECT_NO_ARG);
    m[AW_AI_FX_RALLY_HUMANOID]=AW_EffectsMagnitude(r,AW_EFFECT_RALLY_HUMANOID,AW_EFFECT_NO_ARG);
    m[AW_AI_FX_RALLY_CREATURE]=AW_EffectsMagnitude(r,AW_EFFECT_RALLY_CREATURE,AW_EFFECT_NO_ARG);
    m[AW_AI_FX_TURN_UNDEAD]=AW_EffectsMagnitude(r,AW_EFFECT_TURN_UNDEAD,AW_EFFECT_NO_ARG);
    if(m[AW_AI_FX_TURN_UNDEAD]!=0 && a->kind!=0 && AW_ActorBase(a->base,&b))undead=b.type==2;   /* 2: undead */
    return AW_CombatAiEffects(m,a->kind==0,undead,mod);
}
/* the same for an actor's edict, never the player's; its record is not made here (an actor with an effect has one) */
static int ai_effects_edict(edict_t *e,int mod[2]){
    uint32_t r=e && e!=sv_player?ref_of_edict(e):0;
    mod[0]=mod[1]=0;
    if(!r || !AW_EffectsCountOn(r))return 0;
    return ai_effects_of(AW_ActorGet(r,AW_ACTOR_NONE,0),mod);
}
/* one step DT of the effects on actor A (reference OWNER, edict E), alive: 1 when they changed anything.
 * MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74: the record holds the fight's live values before the step (the frame's store,
 * actors_from_fights, has just written the sheet onto it: AW_MwscriptTick runs it right before) and the sheet takes the
 * step's changes after it (record_onto_sheet): before, a fighter's Damage Magicka or Absorb Magicka changed only its
 * record, which the next frame's store wrote over, and a Drain's end gave nothing back; OpenMW 0.53 spelleffects.cpp
 * 697-722 and 777-807 act on the one stat. Its health goes by the fight's own path first (AW_CombatSpellHit: a death in
 * the fight). */
static int npc_effects_step(edict_t *e,aw_actor_t *a,uint32_t owner,float dt){
    float before=a->dyn_cur[0];
    if(!AW_EffectsTick(a,dt))return 0;
    if(a->dyn_cur[0]!=before)AW_CombatSpellHit(e,a->dyn_cur[0],0);
    record_onto_sheet(e,a);
    /* the death first (a Soultrap on it fills its gem, ENCHANTING-61), then its spells go */
    if(AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0])){if(!(a->flags&AWL_DEAD))AW_ActorKill(a);AW_EffectsForget(owner);}
    AW_MwvmStateChanged();
    return 1;
}
/* REST-HOURS-NPC-EFFECTS-NOT-RUN-75: the hours of a rest, a wait, a training, a paid ride or a jail stay (aw_wait.c, one
 * AW_MwscriptEffectsAdvance an hour, 3600 / timescale seconds) age the effects of every person and creature near the
 * player by the same seconds, as OpenMW 0.53 Actors::rest does (actors.cpp 1903-1935: hours x 3600 / timescale,
 * adjustMagicEffects on each actor within the actors processing range, 7168 original units, and on a dead one whatever
 * its distance). Before, only the player's ran: in v0.0.75-dev9 a summoner's 60-second Summon Skeletal Minion still
 * fought after a training's two hours (240 s at timescale 30), so the summoner, his 20-second Calm ended in OpenMW,
 * joined its fight instead of attacking on sight. The actors are the frame tick's (npc_effects_tick: a record in the
 * pool and an edict in the loaded world), each stepped once by the hour's seconds (npc_effects_step: its health to its
 * fight, its sheet); a dead one's effects go, as at the frame. Not done here: the waking hours' fatigue of the others
 * (restoreDynamicStats, the player's alone: aw_wait.c AW_RestRestore), their packages' fast forward (fastForwardAi). */
static unsigned long rest_passes,rest_aged,rest_far;
static int npc_effects_rest(float seconds){
    uint32_t owners[AW_EFFECTS_MAX];int n=AW_EffectsOwners(owners,AW_EFFECTS_MAX),i,aged=0;
    const float range=1792.0f;   /* OpenMW's "actors processing range" (files/settings-default.cfg [Game], default 7168,
                                  * Settings::game().mActorsProcessingRange in Actors::rest) x 0.25 */
    if(!sv_player || !(seconds>0))return 0;
    rest_passes++;
    for(i=0;i<n;i++){
        edict_t *e=fx_edict(owners[i]);aw_actor_t *a;vec3_t d;
        if(!e || !(a=AW_ActorGet(owners[i],AW_ACTOR_NONE,0)))continue;
        if(a->flags&AWL_DEAD){AW_EffectsForget(owners[i]);continue;}
        VectorSubtract(e->v.origin,sv_player->v.origin,d);
        if(DotProduct(d,d)>range*range){rest_far++;continue;}
        npc_effects_step(e,a,owners[i],seconds);aged++;rest_aged++;
    }
    return aged;
}
/* SPELL-EFFECTS-57 (aw_ambient.c "Command", its aw_ambient_commander): who commands E now (OpenMW 0.53 actors.cpp
 * isCommanded 70-87): the caster of an active Command of E's own kind (Command Humanoid on a person, Command Creature
 * on a creature) whose magnitude reaches E's level; NULL none, or that caster is not here */
static edict_t *command_holder(edict_t *e){
    uint32_t r=e && e!=sv_player?ref_of_edict(e):0,c;aw_actor_t *a;
    if(!r || !AW_EffectsCountOn(r) || !(a=AW_ActorGet(r,AW_ACTOR_NONE,0)))return NULL;
    c=AW_EffectsCommander(r,a->kind==0?AW_EFFECT_COMMAND_HUMANOID:AW_EFFECT_COMMAND_CREATURE,(float)a->level);
    if(c==AW_EFFECT_NO_CASTER)return NULL;
    return c==AW_ACTOR_PLAYER_REF?sv_player:fx_edict(c);
}
static float command_scan_at;
/* the NPCs' and creatures' effects on the game clock: only those whose record is in the pool and whose edict is in
 * the loaded world tick (OpenMW updates the actors of the active cells); their health goes to the fight */
static void npc_effects_tick(float dt){
    uint32_t owners[16];int n=AW_EffectsOwners(owners,16),i,mod[2],commands_now=sv.time>=command_scan_at;
    /* SPELL-EFFECTS-57: once a second each one a Command holds follows its commander (aw_ambient.c keeps a command
     * once started; this starts it again after a load, whose save kept the Command and the package under it) */
    if(commands_now)command_scan_at=(float)sv.time+1.0f;
    for(i=0;i<n;i++){
        edict_t *e=fx_edict(owners[i]);aw_actor_t *a;
        if(!e || !(a=AW_ActorGet(owners[i],AW_ACTOR_NONE,0)))continue;
        /* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68: a dead actor's active spells go, an always-active spell's regeneration
         * too (OpenMW 0.53 actors.cpp 1847: getActiveSpells().clear at the death), however it died */
        if(a->flags&AWL_DEAD){AW_EffectsForget(owners[i]);continue;}
        /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 (OpenMW 0.53 activespells.cpp 357-363, the classic calm, on by default): while
         * its own kind's Calm is on, the actor's fight stops at every update, its kept fight order with it */
        if(ai_effects_of(a,mod)&AW_AI_FX_CALM){
            if(a->flags&AWL_COMBAT){AW_ActorOrder(a,0);calm_orders++;AW_MwvmStateChanged();}
            if(AW_CombatActorState(e)==1 && AW_CombatActorEnd(e)){
                calm_stops++;
                if(Cvar_VariableValue("aw_combat_readout"))
                    Con_Printf("Combat: %s is calmed (Fight %d, the Calm's change %d): its fight ends\n",
                               e->v.netname?pr_strings+e->v.netname:"an actor",(int)AW_ActorStat(a,AWA_FIGHT),mod[0]);
            }
        }
        if(commands_now){edict_t *by=command_holder(e);if(by)AW_AmbientCommandStart(e,by);}
        npc_effects_step(e,a,owners[i],dt);
    }
}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72, aw_bound.h AW_BoundActorWant): the Bound effects on any person or creature but
 * the player (the player's: aw_cast.c bound_frame, aw_bound.c AW_BoundStep). Each live record of the pool that has an
 * active effect or carries a bound item carries one item for each active entry of its effect (Bound Gloves: both
 * gauntlets), on its record, while it lives and has an inventory store (an NPC, or a creature whose record has the
 * weapon and shield flag); at each entry's end one goes, at its death all go. v0.0.74: its record wears or holds the bound
 * item at once in the item's slot, and what its own list had there gives way until the bound item goes (aw_actorstate.h
 * AW_ActorBoundSlots; OpenMW 0.53 spelleffects.cpp addBoundItem 184-217 equips it at once, removeBoundItem 219-276
 * autoEquip at the end): HasItemEquipped, a body's search and its fight read that. When a bound weapon came or went,
 * the actor, if it fights, takes up at its next think the bound weapon its record holds, whatever it rates, else its best
 * weapon left or its fists (aw_combat.c AW_CombatWeighAgain, rerate); when a bound armour piece came or went, its sheet
 * takes the piece's armour rating, its shield and its hit sound, or its own again (AW_CombatWornAgain, worn_bound); in
 * werewolf form it keeps its claws. How many it carries is read from its record's changes (no actor's own list names a
 * bound item: tools/mwscript/actors.py bound_items_carried). An item's row by its id (console_item_row, the build's
 * AIDX: about 13 short reads of the disk; a build without the rows gives none) is looked up the first time an actor has
 * an active entry of its effect, and kept (the ids, from the game settings, and the rows do not change in play).
 * BOUND-ACTORS-LOOKUP-STALL-72: the first version looked all twelve up at every change of the effects (any actor's
 * effect starting or ending, a New Game, a load): about 170 disk reads in one frame, 12 to 30 s frames on the gate's
 * emulator after the Hors preset's arrival (gates 17106 and 17107, the boot smoke's autosave check). Cost now: every
 * 0.25 s, and at once after an effect changed, while an effect is active or a record carries a bound item, a look at
 * each record of the pool in memory; the disk only for an item's first use in the run. Not covered: a record that
 * carries a bound item from a save whose effect ended before the first look after the load (the row is never looked
 * up for it then). */
const char *AW_CastBoundId(int i);   /* aw_cast.c: the bound items' ids by the player's host (its game settings) */
static int console_item_row(const char *id);   /* below: an item's row by its id (the build's AIDX) */
int AW_CombatWeighAgain(edict_t *e);   /* aw_combat.c (not in aw_combat.h, the CHIM world's key) */
int AW_CombatWornAgain(edict_t *e);    /* the same (v0.0.74) */
static int bound_rows[AW_BOUND_ITEMS],bound_weapon[AW_BOUND_ITEMS];static unsigned char bound_known[AW_BOUND_ITEMS];
static int bound_holders;
static unsigned long bound_actor_generation,bound_actor_given,bound_actor_taken,bound_actor_weighs,bound_actor_worn;
static double bound_actor_next;
static int bound_carried(const aw_actor_t *a,int row){
    int k,n=0;
    for(k=0;k<a->nitems;k++)if(a->items[k].item==row)n+=a->items[k].change;
    return n>0?n:0;
}
/* bound item I's row (-1 none in the build), looked up once in the run */
static int bound_row(int i){
    if(!bound_known[i]){
        const char *id=AW_CastBoundId(i);aw_item_t it;
        bound_known[i]=1;
        bound_rows[i]=id?console_item_row(id):-1;
        bound_weapon[i]=bound_rows[i]>=0 && AW_ActorItem(bound_rows[i],&it) && it.kind==AWK_WEAPON;
        if(bound_rows[i]>=0)AW_ActorBoundItem(bound_rows[i]);   /* v0.0.74: its record wears it (aw_actorstate.h) */
    }
    return bound_rows[i];
}
/* v0.0.74: bound item I's row for aw_combat.c (the held models an actor's spells may give it, spares_of); -1 none */
int AW_MwscriptBoundRow(int i);
int AW_MwscriptBoundRow(int i){return i>=0 && i<AW_BOUND_ITEMS?bound_row(i):-1;}
static void bound_actors_tick(void){
    int s,i,slots,holders=0,changed=0,fresh=AW_EffectsGeneration()!=bound_actor_generation;
    if(!AW_MwvmScriptCount())return;   /* the compiled file not loaded yet: the rows are looked up once it is */
    if(!fresh && (realtime<bound_actor_next || (!AW_EffectsCount() && !bound_holders)))return;
    bound_actor_next=realtime+.25;bound_actor_generation=AW_EffectsGeneration();
    slots=AW_ActorRecordSlots();
    for(s=0;s<slots;s++){
        aw_actor_t *a=AW_ActorRecordAt(s);aw_actor_base_t b;int alive,holds=-1,any=0,carries=0,weapon_moved=0,armour_moved=0;
        if(!a || !a->reference || a->reference==AW_ACTOR_PLAYER_REF)continue;
        for(i=0;i<AW_BOUND_ITEMS && !any;i++)any=bound_known[i] && bound_rows[i]>=0 && bound_carried(a,bound_rows[i])>0;
        if(!any && !AW_EffectsCountOn(a->reference))continue;
        alive=!(a->flags&AWL_DEAD) && !AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0]);
        for(i=0;i<AW_BOUND_ITEMS;i++){
            int row,have,want,n,entries=AW_EffectsEntries(a->reference,AW_BoundEffect(i));
            if(!entries && !bound_known[i])continue;   /* no entry and never given in this run: nothing to look up */
            if((row=bound_row(i))<0)continue;
            have=bound_carried(a,row);
            if(holds<0)holds=a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b) && b.holds;
            want=AW_BoundActorWant(entries,alive,holds);
            if(want>have && AW_ActorAddItem(a,row,want-have)){
                bound_actor_given+=(unsigned long)(want-have);changed=1;have=want;weapon_moved|=bound_weapon[i];
                armour_moved|=!bound_weapon[i];
            }else if(want<have && (n=AW_ActorRemoveItem(a,row,have-want))>0){
                /* its set is put on again when it goes (MWSCRIPT-ADDITEM-NO-EQUIP-68): its armour too */
                bound_actor_taken+=(unsigned long)n;changed=1;have-=n;weapon_moved|=bound_weapon[i];armour_moved=1;
            }
            carries+=have>0;
        }
        holders+=carries>0;
        if(weapon_moved || armour_moved){   /* its fight, if it has one, takes it up (a dead one is asked nothing) */
            edict_t *e=edict_of(entity_of_reference(a->reference));
            if(e && !e->free && weapon_moved)bound_actor_weighs+=(unsigned long)AW_CombatWeighAgain(e);
            if(e && !e->free && armour_moved)bound_actor_worn+=(unsigned long)AW_CombatWornAgain(e);
        }
    }
    bound_holders=holders;
    if(changed)AW_MwvmStateChanged();
}
/* "dbg cast spell list": the other actors' bound items given and taken since the start, and how many records carry one */
static void bound_actors_report(void){
    int i,found=0,looked=0;
    for(i=0;i<AW_BOUND_ITEMS;i++){looked+=bound_known[i];found+=bound_known[i] && bound_rows[i]>=0;}
    if(bound_actor_given || bound_actor_taken || bound_holders)
        Con_Printf("Bound items of other actors: %lu given, %lu taken, %d carry one now, %lu fights took up a bound weapon "
                   "or their own again, %lu put bound armour on or off (%d of %d items looked up, %d in the build)\n",
                   bound_actor_given,bound_actor_taken,bound_holders,bound_actor_weighs,bound_actor_worn,looked,
                   AW_BOUND_ITEMS,found);
}
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (v0.0.70, aw_spellstore.h): the game clock in game minutes (days x 1440 + the
 * minute of the day), for Corprus' worsenings; 0 before the clock is ready */
static long game_minutes(void){
    long days,ms;
    if(!AW_ClockEnsure())return 0;
    days=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days");ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    return (days<0?0:days)*1440L+(ms<0?0:ms)/60000L;
}
/* the share of a Sun Damage that lands now (aw_effects.h aw_effects_sun, OpenMW 0.53 spelleffects.cpp 760-776): only
 * where the sky is drawn (an exterior and the districts that behave like one; the actors that tick are the player's
 * and those of the loaded place), by the hour and the weather's Glare View; fMagicSunBlockedMult from the image's
 * levelling settings (tools/prepare_levelup.py GAME_VALUES), read once; an image built before it: Morrowind.esm's 0.5 */
static float sun_blocked=-1;
static float sun_share_now(uint32_t owner){
    long ms;
    (void)owner;
    if(!R_SkyExterior() || !AW_ClockEnsure())return 0;
    if(sun_blocked<0 && !AW_LevelupGameValue("fMagicSunBlockedMult",&sun_blocked))sun_blocked=.5f;
    ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");
    return AW_SpellStoreSunShare((float)ms/3600000.0f,AW_WeatherSunVisibility(),sun_blocked);
}
/* Corprus' worsenings (aw_spellstore.h): the player's, with the game's own line (sMagicCorprusWorsens, OpenMW 0.53
 * spelleffects.cpp 1249-1250), and those of the people in the pool whose record is loaded and alive (OpenMW updates
 * the actors of the active cells); one a frame while one is due */
static void corprus_tick(void){
    uint32_t owners[8];int n=AW_SpellStoreCorprusOwners(owners,8),i;long now=game_minutes();
    for(i=0;i<n;i++){
        aw_actor_t *a;
        if(owners[i]==AW_ACTOR_PLAYER_REF){
            if(!(a=player_record()) || AW_SpellStoreCorprusTick(a,now)<=0)continue;
            player_store(a);AW_MwvmStateChanged();
            {char line[160];
             if(!AW_LevelupGameText("sMagicCorprusWorsens",line,sizeof(line)))strcpy(line,"Your case of Corprus has worsened.");
             AW_MsgBoxShow(line,NULL,0);}
            continue;
        }
        if(!(a=AW_ActorGet(owners[i],AW_ACTOR_NONE,0)) || (a->flags&AWL_DEAD))continue;
        if(AW_SpellStoreCorprusTick(a,now)>0)AW_MwvmStateChanged();
    }
}
/* OWN-LIST-REGEN-NOT-ACTING-70 (aw_spellstore.h): the own lists' regenerations of the actors in the loaded world (OpenMW
 * updates the actors of the active cells), a second at a time with the seconds gathered (the same rate as a frame's
 * share; one pass of the kept references a second, not one a frame): a fighter's on its fight sheet, the live values
 * while it fights (aw_combat.c AW_CombatSlotRestore), anyone else's on its record; a dead one is left. The edict of a
 * reference is the map's sorted table's (a binary search, kept per reference), and at most one walk of the edicts a
 * second for one not in the table (a streamed resident spawned after it), the references taking turns. Cost: about
 * 64 x (a record look-up and a table search) a second while any is kept; nothing per frame; no file read; 512 bytes. */
static int edict_of_ref(uint32_t key);   /* below */
int AW_CombatSlotRestore(edict_t *e,float health,float fatigue,float magicka,float magicka_max);   /* aw_combat.c */
static struct {uint32_t owner;int entity;} regen_edicts[AW_SPELLSTORE_REGEN];
static float regen_seconds;static int regen_turn;   /* regen_ticks, regen_fights, regen_records: above */
static edict_t *regen_edict(uint32_t ref,int may_walk){
    int k,slot=-1,n;edict_t *e;
    for(k=0;k<AW_SPELLSTORE_REGEN;k++){if(regen_edicts[k].owner==ref){slot=k;break;}if(slot<0 && !regen_edicts[k].owner)slot=k;}
    if(slot<0)slot=(int)(ref%AW_SPELLSTORE_REGEN);
    if(regen_edicts[slot].owner==ref && (e=edict_of(regen_edicts[slot].entity))!=NULL && !e->free && ref_of_edict(e)==ref)
        return e;
    e=edict_of(entity_of_reference(ref));
    if(!e || e->free || ref_of_edict(e)!=ref){
        if(!may_walk || (n=edict_of_ref(ref))<=0 || !(e=edict_of(n)))return NULL;
    }
    regen_edicts[slot].owner=ref;regen_edicts[slot].entity=NUM_FOR_EDICT(e);
    return e;
}
static void regen_tick(float dt){
    uint32_t owners[AW_SPELLSTORE_REGEN];float rate[3],seconds;int n,i,fight,turn;
    if(!(dt>0))return;
    regen_seconds+=dt;
    if(regen_seconds<1.0f)return;
    seconds=regen_seconds>5.0f?5.0f:regen_seconds;regen_seconds=0;regen_ticks++;   /* a long frame: at most 5 s at once */
    n=AW_SpellStoreRegenOwners(owners,AW_SPELLSTORE_REGEN);
    turn=n>0?regen_turn%n:0;   /* the one reference that may walk the edicts this second */
    for(i=0;i<n;i++){
        aw_actor_t *a;edict_t *e;
        if(!(a=AW_ActorGet(owners[i],AW_ACTOR_NONE,0)) || (a->flags&AWL_DEAD) || !AW_SpellStoreRegenRate(owners[i],rate))continue;
        if(!(e=regen_edict(owners[i],i==turn)))continue;   /* not in the loaded world */
        fight=AW_CombatSlotState(e,NULL);
        if(fight==2)continue;   /* dead in its fight */
        if(fight==1){
            if(AW_CombatSlotRestore(e,rate[0]*seconds,rate[2]*seconds,rate[1]*seconds,a->dyn_base[1]))regen_fights++;
            continue;
        }
        if(AW_SpellStoreRegenTick(a,seconds)){regen_records++;AW_MwvmStateChanged();}
    }
    regen_turn++;
}
/* REST-WAIT-59 (aw_wait.c): the spell effects over SECONDS of passing time (a rest, a wait, a training, a paid ride, a
 * jail stay), as the frame's tick does (OpenMW Actors::rest: adjustMagicEffects by the elapsed time): the player's, and
 * since v0.0.75 every person's and creature's within the actors processing range (npc_effects_rest,
 * REST-HOURS-NPC-EFFECTS-NOT-RUN-75) */
void AW_MwscriptEffectsAdvance(float seconds){
    aw_actor_t *p;
    if(!(seconds>0) || !AW_EffectsCount())return;
    if((p=player_record()) && AW_EffectsTick(p,seconds)){player_store(p);AW_MwvmStateChanged();}
    npc_effects_rest(seconds);
}
/* CELL-CHANGES-59 slice 4: an NPC's disposition changed by a script (SetDisposition, ModDisposition) or a conversation
 * is kept by its reference on the world change list (OpenMW 0.51 npcstats: the base disposition is the NPC's own
 * saved state), so it outlives the 128-record pool (ACTOR-STATE-POOL-LIMITS-54); back at the data's value it goes. */
static int disposition_key_ok(uint32_t ref){return ref && ref!=AW_ACTOR_PLAYER_REF && !(ref&0x7F000000U);}
static void disposition_keep(aw_actor_t *a){
    aw_actor_base_t b;int now;
    if(!a || !aw_ledger_on || !disposition_key_ok(a->reference) || !AW_ActorBase(a->base,&b) || b.kind!=0)return;
    now=(int)AW_ActorStat(a,AWA_DISPOSITION);
    if(now==(int)b.disposition)AW_LedgerValueDrop(&aw_ledger,AW_LEDGER_DISPOSITIONS,a->reference);
    else AW_LedgerValueSet(&aw_ledger,AW_LEDGER_DISPOSITIONS,a->reference,now);
}
/* a record made again (or kept) takes the list's disposition */
static aw_actor_t *disposition_restore(aw_actor_t *a){
    int32_t d;
    if(a && aw_ledger_on && a->kind==0 && disposition_key_ok(a->reference) &&
       AW_LedgerValue(&aw_ledger,AW_LEDGER_DISPOSITIONS,a->reference,&d) && (int)AW_ActorStat(a,AWA_DISPOSITION)!=d)
        AW_ActorSetStat(a,AWA_DISPOSITION,(float)d);
    return a;
}
/* the disposition of REFERENCE when no live record has it: the list's, else BASE */
static int disposition_kept(unsigned long reference,int base){
    int32_t d;
    return aw_ledger_on && disposition_key_ok((uint32_t)reference) &&
           AW_LedgerValue(&aw_ledger,AW_LEDGER_DISPOSITIONS,(uint32_t)reference,&d)?(int)d:base;
}
/* MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68: a person's own reputation. OpenMW 0.53 keeps it on the reference's
 * NpcStats (mwscript/dialogueextensions.cpp OpGetReputation / OpSetReputation / OpModReputation 202-239 act on the
 * reference, a dialogue result's implicit one being the speaker; mwmechanics/npcstats.cpp setReputation holds it to 0
 * .. 255; components/esm3/npcstats.cpp saves it, REPU), and reads it in the speaker's Reputation condition
 * (mwdialogue/filter.cpp 507-510) and the persuasion ratings (mwmechanics/mechanicsmanagerimp.cpp 47-76). Here: the
 * record's value (the actor table) until a script changes it, then the named fact "amiwind:rep:<reference>" of the
 * world change list (saved with the game, emptied with the list at New Game, aw_save.c AW_SaveReset; back at the
 * record's value it goes; a script-made reference's goes when its key comes free, key_forget), so it outlives the
 * record pool as the disposition does. Before, a person's Set and ModReputation did nothing and GetReputation read the
 * record. -1: not a person (a creature has no reputation; OpenMW stops such a script). */
static void reputation_fact(uint32_t reference,char id[32]){sprintf(id,"amiwind:rep:%lu",(unsigned long)reference);}
static int person_reputation(const aw_actor_t *a){
    aw_actor_base_t b;char id[32];int32_t kept;
    if(!a || !AW_ActorBase(a->base,&b) || b.kind!=0)return -1;
    if(aw_ledger_on && disposition_key_ok(a->reference)){
        reputation_fact(a->reference,id);
        if(AW_LedgerFact(&aw_ledger,id,&kept))return (int)kept;
    }
    return (int)b.reputation;
}
/* set it (held to 0 .. 255); 0 when it cannot be kept (not a person, not a reference's key, the list full) */
static int person_reputation_set(const aw_actor_t *a,int value){
    aw_actor_base_t b;char id[32];
    if(person_reputation(a)<0 || !aw_ledger_on || !disposition_key_ok(a->reference) || !AW_ActorBase(a->base,&b))return 0;
    reputation_fact(a->reference,id);
    value=value<0?0:value>255?255:value;
    if(value==(int)b.reputation){(void)AW_LedgerFactDrop(&aw_ledger,id);return 1;}
    return AW_LedgerFactSet(&aw_ledger,id,value);
}
/* a key that comes free (key_forget): the next actor given it starts with its record's reputation */
static void reputation_forget(uint32_t key){
    char id[32];
    if(!aw_ledger_on || !disposition_key_ok(key))return;
    reputation_fact(key,id);(void)AW_LedgerFactDrop(&aw_ledger,id);
}
/* CRIME-59 (GUARD-RESIST-ARREST-NOTHING-61): the loaded edict of placed reference REF, NULL none. A dialogue
 * result's instance carries the speaker's reference but no entity, so its StartCombat ("Resist Arrest.") found no
 * actor and the guard did nothing. One walk of the edicts, only for such a call. */
static edict_t *speaker_edict(uint32_t ref){
    int i;eval_t *v;
    if(!ref || !sv.active)return NULL;
    for(i=1;i<sv.num_edicts;i++){
        edict_t *x=EDICT_NUM(i);
        if(!x->free && (v=field_ref(x))!=NULL && v->_float>0 && (uint32_t)v->_float==ref)return x;
    }
    return NULL;
}
/* The record a script's target names: the player's, its own object's, or another object's (its one placed
 * reference and the OACT table). EDICT: the actor's edict when its map has it loaded. */
/* the records the scripts' actor functions made since the start: any function (actor_of), and a read's
 * (GetHealth and the other reads, host_actor): dbg actorstate counts (ACTOR-HEALTH-STATES-74) */
unsigned long AW_ActorStateGeneration(void);   /* aw_actorstate.c: one more each time the pool makes, loads or empties */
static unsigned long actor_records_made,actor_reads_made;
void AW_MwscriptActorsMade(unsigned long out[2]);
void AW_MwscriptActorsMade(unsigned long out[2]){out[0]=actor_records_made;out[1]=actor_reads_made;}
static aw_actor_t *actor_of(int instance,int target,edict_t **edict){
    aw_mwvm_instance_t *in=AW_MwvmInstance(instance);int row;uint32_t ref;edict_t *e=NULL;
    *edict=NULL;
    if(!AW_MwscriptActors())return NULL;
    if(target==AW_MWVM_PLAYER){*edict=sv_player;return player_record();}
    if(target==AW_MWVM_SELF){
        if(!in || !in->reference || instance<0)return NULL;
        ref=in->reference;e=in->entity>0?edict_of(in->entity):NULL;
        if(!e)e=speaker_edict(ref);   /* a dialogue result's run has no entity of its own: the speaker by its reference */
        if(in->actor_row_ref!=ref){in->actor_row_ref=ref;in->actor_row=row_of_edict(e);}
        row=in->actor_row;
    }else{
        /* an id placed more than once (no one reference): not yet (OpenMW changes the record of every copy) */
        ref=AW_MwvmObjectReference(target);row=AW_MwvmObjectActor(target);
        if(!ref)return NULL;
        e=edict_of(entity_of_reference(ref));
    }
    if(row==AW_ACTOR_NONE)return NULL;
    *edict=e && !e->free?e:NULL;
    {   /* a script's actor function makes the record of an actor that has none, from its base (a read too: counted,
         * dbg actorstate counts) */
        unsigned long generation=AW_ActorStateGeneration();aw_actor_t *a=AW_ActorGet(ref,row,1);
        if(AW_ActorStateGeneration()!=generation)actor_records_made++;
        return disposition_restore(a);
    }
}
/* an engaged NPC: its fighter sheet holds the live dynamic stats (aw_combat.c) */
static aw_fighter_t *fighter_of(edict_t *e){return e && e!=sv_player?(aw_fighter_t *)AW_CombatFighter(e):NULL;}
/* the sheet onto the record and back: the actor health module's copies, the one place they are made
 * (aw_actorhealth.h "THE FIGHT SHEET", ACTOR-HEALTH-STATES-74) */
static void from_fighter(aw_actor_t *a,const aw_fighter_t *f){
    AW_ActorSheetToRecord(a,f);
}
static void to_fighter(const aw_actor_t *a,aw_fighter_t *f){
    AW_ActorRecordToSheet(a,f);
}
/* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72 (aw_effects.h aw_effects_caster): an Absorb's caster with its live values: the
 * player's record from his character (his live health the edict's), an actor's record from the pool (none made) with
 * its fight's sheet read into it when it fights; dead: the player at no health, an actor's record or fight dead */
static aw_actor_t *absorb_caster(uint32_t ref,int *dead){
    aw_actor_t *a;edict_t *e;aw_fighter_t *f;
    if(dead)*dead=0;
    if(ref==AW_ACTOR_PLAYER_REF){
        if(!sv_player || sv_player->free)return NULL;
        if(sv_player->v.health<=0 && dead)*dead=1;   /* dead: its record still given, for an end to take a gain back */
        return player_record();
    }
    if(!ref || !(a=AW_ActorGet(ref,AW_ACTOR_NONE,0)))return NULL;
    if((e=fx_edict(ref))!=NULL && (f=fighter_of(e))!=NULL)from_fighter(a,f);
    if(((a->flags&AWL_DEAD) || AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0])) && dead)*dead=1;
    return a;
}
/* its gain handed back: the player's character (player_store: god mode's hold included), the fight's sheet */
static void absorb_caster_done(aw_actor_t *a){
    edict_t *e;aw_fighter_t *f;
    if(!a)return;
    if(a->reference==AW_ACTOR_PLAYER_REF)player_store(a);
    else if((e=fx_edict(a->reference))!=NULL && (f=fighter_of(e))!=NULL)to_fighter(a,f);
    AW_MwvmStateChanged();
}
/* SPELL-EFFECTS-57 (aw_effects.h aw_effects_wear; OpenMW 0.53 spelleffects.cpp 931-961, disintegrateSlot 139-174): a
 * Disintegrate's POINTS off A's gear. The player's: the weapon in the right hand (Disintegrate Weapon; a thrown one
 * keeps no condition), or the first armour piece worn with a condition in the original's order: the left hand's shield,
 * the cuirass, the left and right pauldron, the left and right gauntlet, the helmet, the greaves, the boots
 * (Disintegrate Armor); never below 0, and a piece at 0 is taken off, kept to be repaired (aw_inventory.c
 * AW_InventoryGearWear, the blows' own route, the fight's sheet kept first and read again after). Another's while it
 * fights: the weapon or the shield of its sheet, at 0 put away as a swing's break puts it (aw_combat_rules.c wear); its
 * armour pieces and its gear out of a fight keep no condition here, so nothing is worn there. 1 when a piece lost
 * points, 0 when none was there. */
int AW_InventoryGearWear(int hit,int points);   /* aw_inventory.c (declared there, beside aw_combat.c's hook) */
static int effect_wear(aw_actor_t *a,int effect,int points){
    static const unsigned char armour[9]={8,0,4,5,6,7,1,2,3};   /* aw_combat.h AW_CombatArmorHitSlot numbers */
    int i,r=-1;
    if(!a || points<=0)return 0;
    if(a->reference==AW_ACTOR_PLAYER_REF){
        AW_CombatEquipmentStore();
        if(effect==AW_EFFECT_DISINTEGRATE_WEAPON)r=AW_InventoryGearWear(9,points);
        else for(i=0;i<9 && r<0;i++)r=AW_InventoryGearWear(armour[i],points);
        AW_CombatEquipmentChanged();
    }else{
        aw_fighter_t *f=fighter_of(fx_edict(a->reference));float *h=NULL;
        if(f && !f->dead){
            if(effect==AW_EFFECT_DISINTEGRATE_WEAPON){if(f->weapon && f->weapon_health_max>0)h=&f->weapon_health;}
            else if(f->shield && f->shield_health_max>0)h=&f->shield_health;
        }
        if(h && *h>0){
            *h-=(float)points<*h?(float)points:*h;r=0;
            if(*h<=0){
                *h=0;r=1;
                if(effect==AW_EFFECT_DISINTEGRATE_WEAPON){f->weapon=0;f->weapon_skill=AW_SK_H2H;}else f->shield=0;
            }
        }
    }
    if(r<0){wear_none++;return 0;}
    wear_points+=(unsigned long)points;
    if(r==1)wear_broken++;
    Con_DPrintf("Spell: %s took %d points of condition off %s gear%s\n",effect==AW_EFFECT_DISINTEGRATE_WEAPON?
                "Disintegrate Weapon":"Disintegrate Armor",points,a->reference==AW_ACTOR_PLAYER_REF?"your":"its",
                r==1?", the piece broke and was taken off":"");
    return 1;
}
static int is_actor(const edict_t *e);
/* MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66: a script's SetHealth, ModHealth or ModCurrentHealth that takes a living NPC or
 * creature under 1 health kills it as a blow would (OpenMW 0.51 creaturestats.cpp setDynamic: under 1 is death,
 * whatever the base; SetHealth 0 sets the base to 0 too): the record's death once (AW_ActorHealthDeath: OnDeath, the
 * dead count, an essential character's box), and on its loaded edict the fight's death, or the body a fight leaves
 * when it is not fighting (aw_fall.c landed does the same). WAS_DEAD and BEFORE: the record before the call. */
static unsigned long script_deaths;
static void script_death(aw_actor_t *a,edict_t *e,int was_dead,float before){
    if(!AW_ActorHealthDeath(a,was_dead,before))return;
    if(is_actor(e) && !AW_CombatSpellHit(e,0,0))AW_CombatTestEngage(e,1);
    script_deaths++;
}
/* ACTOR-DROWNING-NOT-CARRIED-67 (aw_drown.c): an NPC loses LOSS health as a script's ModCurrentHealth -LOSS takes it
 * (the fight's sheet read first and written back, OpenMW's setHealth in updateDrowning), its death by the path above;
 * 1 when this loss killed it, 0 when not, -1 when the edict has no NPC record. */
int AW_MwscriptActorHurt(edict_t *e,float loss){
    aw_actor_t *a=record_of_edict(e);aw_fighter_t *f;int was_dead;float before;unsigned long died=script_deaths;
    if(!a || a->kind!=0 || a->reference==AW_ACTOR_PLAYER_REF)return -1;
    if(!(loss>0))return 0;
    f=fighter_of(e);from_fighter(a,f);
    was_dead=(a->flags&AWL_DEAD)!=0;before=a->dyn_cur[0];
    AW_ActorModCurrent(a,AWA_HEALTH,-loss);
    script_death(a,e,was_dead,before);
    to_fighter(a,f);
    return script_deaths!=died;
}
/* MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 (OpenMW 0.53 worldimp.cpp hurtStandingActors, hurtCollidingActors: any actor's
 * health, a person's or a creature's, setHealth): a living person or creature E loses LOSS health from the world (a
 * trap, a scalding pool), its fight's sheet read first and written back, its death by the path above; 1 died now, 0
 * not, -1 no record of a living one (the player is AW_CombatHurtPlayer's) */
static int actor_world_hurt(edict_t *e,float loss){
    aw_actor_t *a=record_of_edict(e);aw_fighter_t *f;float before;unsigned long died=script_deaths;
    if(!a || a->reference==AW_ACTOR_PLAYER_REF || (a->flags&AWL_DEAD) || !(loss>0))return -1;
    f=fighter_of(e);from_fighter(a,f);
    before=a->dyn_cur[0];
    AW_ActorModCurrent(a,AWA_HEALTH,-loss);
    script_death(a,e,0,before);
    to_fighter(a,f);
    return script_deaths!=died;
}
/* the reference of an NPC edict's record (0: none, or not an NPC) */
uint32_t AW_MwscriptNpcReference(edict_t *e){
    aw_actor_t *a=record_of_edict(e);
    return a && a->kind==0 && a->reference!=AW_ACTOR_PLAYER_REF?a->reference:0;
}
static int disposition_derived(const aw_actor_t *a);   /* GetDisposition's value (below, MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68) */
/* PLAYER-FORTIFY-END-AS-DAMAGE-61: a script's SetStrength or ModStrength (and the skills') on the player sets the base
 * anew and clears the modifier and the damage, then what is below 0 of the value it keeps is damage (OpenMW 0.53
 * statsextensions.cpp OpSetAttribute setBase(value, true), modStat 45-65 setModifier; stat.cpp setModifier) */
static void player_damage_set(const aw_actor_t *a,int stat){
    short *d=AW_EffectsPlayerDamage(),m;
    if(stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8){m=a->attr_mod[stat-AWA_ATTRIBUTE];d[stat-AWA_ATTRIBUTE]=(short)(m<0?-m:0);}
    else if(stat>=AWA_SKILL && stat<AWA_SKILL+27){m=a->skill_mod[stat-AWA_SKILL];d[8+stat-AWA_SKILL]=(short)(m<0?-m:0);}
}
static aw_mwcell_t host_actor(int instance,int target,int verb,int stat,aw_mwcell_t value){
    aw_mwcell_t out;edict_t *e;unsigned long generation=AW_ActorStateGeneration();
    aw_actor_t *a=actor_of(instance,target,&e);aw_fighter_t *f;
    int whole=stat>=AWA_LEVEL && verb!=AWV_RATIO,was_dead;float v,before;unsigned hello_was;
    out.i=0;actor_calls++;
    if(!a){actor_misses++;return out;}
    f=fighter_of(e);
    if(verb==AWV_GET || verb==AWV_RATIO){
        if(AW_ActorStateGeneration()!=generation)actor_reads_made++;   /* its record made from its base by the read */
        /* ACTOR-HEALTH-STATES-74: a read writes nothing. A fighter's live values are read from its sheet over a copy of
         * its record (before, the sheet was written into the record first: a script's GetHealth during a fight was a
         * sync of its own, and a look at the record hid what the frame's sync had missed) */
        aw_actor_t view;const aw_actor_t *r=a;
        if(f){AW_ActorSheetView(a,f,&view);r=&view;}
        if(verb==AWV_RATIO)out.f=AW_ActorRatio(r,stat);
        else if(stat==AWA_ONDEATH)out.i=AW_ActorOnDeath(a);   /* its one-time mark is the record's */
        else if(stat==AWA_DISPOSITION)out.i=(int32_t)disposition_derived(r);   /* toward the player (below) */
        else if(stat==AWA_FIGHT || stat==AWA_FLEE){
            /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72: GetFight and GetFlee read the value with the Fight and Flee effects on the
             * actor now, uncapped (OpenMW 0.53 aiextensions.cpp OpGetAiSetting 270: getModified(false)) */
            int mod[2];ai_effects_of(r,mod);
            out.i=(int32_t)AW_CombatAiSetting((int)AW_ActorStat(r,stat),mod[stat==AWA_FLEE],0);
        }
        else if(whole)out.i=(int32_t)AW_ActorStat(r,stat);
        else out.f=AW_ActorStat(r,stat);
        return out;
    }
    from_fighter(a,f);   /* a change: the fight's live values onto the record, the change, then back onto the sheet */
    /* the ash vampires' script takes 50 health, 50 fatigue and 250 magicka from dagoth_ur_1 at each of their deaths,
     * from afar and after he is gone: ModHealth, ModFatigue and ModMagicka on him are ignored while he is not loaded,
     * as OpenMW does (statsextensions.cpp OpModDynamic), or six deaths leave him with no health before the player
     * meets him. Only those three: OpenMW's OpModAttribute has no such exception, so his Strength, Willpower and Speed
     * fall by 5 a death. Up to v0.0.75-dev12 every stat's change was dropped here, found by reading OpenMW's source
     * for DAGOTH-UR-HEALTH-RULE-TEST-75 (tests/test_actor_health_native.py holds both halves) */
    if(dagoth_ur_1==-2)dagoth_ur_1=AW_ActorFind("dagoth_ur_1");
    if(target>=0 && !e && verb==AWV_MOD && stat>=AWA_HEALTH && stat<=AWA_FATIGUE && a->base==(uint16_t)dagoth_ur_1)
        return out;
    v=whole?(float)value.i:value.f;
    was_dead=(a->flags&AWL_DEAD)!=0;before=a->dyn_cur[0];hello_was=a->hello;
    if(verb==AWV_SET)AW_ActorSetStat(a,stat,v);
    else if(verb==AWV_MOD)AW_ActorModStat(a,stat,v);
    else AW_ActorModCurrent(a,stat,v);
    /* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: a SetHello or ModHello that changed the value reaches the loaded actor's
     * greeting distance at once (aw_glut.h THE LIVE HELLO; OpenMW 0.53 actors.cpp updateGreetingState 527-528 reads
     * the Hello each time). Only on a change: CharGenClassNPC's SetHello 30 runs every frame and writes once. */
    if(stat==AWA_HELLO && e && e!=sv_player && a->hello!=hello_was)AW_GlutHelloSet(e,a->hello);
    if(a->reference==AW_ACTOR_PLAYER_REF && (verb==AWV_SET || verb==AWV_MOD))player_damage_set(a,stat);
    if(stat==AWA_DISPOSITION)disposition_keep(a);   /* slice 4: on the world change list */
    if(stat==AWA_HEALTH && a->reference!=AW_ACTOR_PLAYER_REF)script_death(a,e,was_dead,before);
    if(a->reference==AW_ACTOR_PLAYER_REF)player_store(a);
    to_fighter(a,f);
    return out;
}
static void folded_item_id(int item,char *out,int capacity){
    aw_item_t it;int i;
    out[0]=0;
    if(!AW_ActorItem(item,&it) || !read_string(it.id,out,capacity))return;
    for(i=0;out[i];i++)if(out[i]>='A' && out[i]<='Z')out[i]=(char)(out[i]+32);
}
/* DIALOGUE-ITEM-NOTICE-MISSING-61 (OpenMW 0.51 containerextensions.cpp OpAddItem / OpRemoveItem): an item a script
 * adds to or removes from the player is told in the conversation while the dialogue window is open (the message box
 * in ShowInDialogueMode_Only: nowhere else), with the game's own lines sNotifyMessage60 (one added), 61 (COUNT added),
 * 62 (one removed), 63 (COUNT removed), the item's name filled in; the game text is read only when one is shown. */
static void item_notice(const char *id,int32_t count,int added){
    static const char *const keys[4]={"sNotifyMessage60","sNotifyMessage61","sNotifyMessage62","sNotifyMessage63"};
    static const char *const fallback[4]={"%s has been added to your inventory.","%d %s has been added to your inventory.",
                                          "%s has been removed from your inventory.","%d %s has been removed from your inventory."};
    char form[160],line[256],number[16];aw_inventory_item_t it;const char *name;int k=(added?0:2)+(count>1),i,o=0;
    if(count<1 || !AW_DialWindowActive())return;
    name=AW_InventoryRead(id,&it) && it.name[0]?it.name:id;
    if(!AW_LevelupGameText(keys[k],form,sizeof(form)) || !form[0])Q_strcpy_bounded(form,fallback[k],sizeof(form));
    Q_snprintf(number,sizeof(number),"%ld",(long)count);
    for(i=0;form[i] && o<(int)sizeof(line)-1;i++){
        const char *put=NULL;
        if(form[i]=='%' && form[i+1]=='s'){put=name;i++;}
        else if(form[i]=='%' && form[i+1]=='d'){put=number;i++;}
        else if(form[i]=='%' && form[i+1]=='%'){i++;}
        if(!put){line[o++]=form[i];continue;}
        while(*put && o<(int)sizeof(line)-1)line[o++]=*put++;
    }
    line[o]=0;
    AW_DialWindowMessage(line);
}
static void script_who(int instance,char *out,int capacity);
static int32_t host_item(int instance,int target,int verb,int item,int32_t count){
    edict_t *e;aw_actor_t *a=actor_of(instance,target,&e);aw_item_t it;
    actor_calls++;
    if(!a && target!=AW_MWVM_PLAYER && aw_ledger_on){
        /* CELL-CHANGES-59 slice 3: a placed container (OpenMW 0.51 containerextensions.cpp OpAddItem, OpRemoveItem,
         * OpGetItemCount on a container's store): its data contents with the world change list's deltas; RemoveItem
         * takes up to what it holds; kept and saved. A script's change is never theft.
         * CONSOLE-ADDITEM-PLACED-CONTAINER-69: the container however the line names it, one rule (target_reference):
         * by its id ("flora_treestump_unique"->AddItem: an object of the file's table), its own script (a container's
         * script with no target) or the console's target (console_begin: a scratch instance on its reference, the
         * target AW_MWVM_SELF). Before, only the id form reached the contents: the console's AddItem on Fargoth's
         * hollow treestump answered 0 and filled nothing (OpenMW 0.51 runs a typed line as a script line on the
         * target, mwgui/console.cpp, so the three forms are one call there). */
        uint32_t ref=target_reference(instance,target);char id[64];int have;
        folded_item_id(item,id,sizeof(id));
        if(ref && id[0] && (have=AW_ContainerCount(ref,id))>=0){
            if(count<0)count=(int32_t)(uint16_t)count;
            if(verb==1 || verb==2){
                if(count)AW_ContainerChange(ref,id,verb==1?count:-count,0);
                AW_MwvmStateChanged();have=AW_ContainerCount(ref,id);
            }
            return have<0?0:have;
        }
    }
    if(!a){actor_misses++;return 0;}
    if(verb && (!AW_ActorItem(item,&it) || it.kind==AWK_UNKNOWN))return 0;   /* an id no record has (OpenMW: refused) */
    if(a->reference==AW_ACTOR_PLAYER_REF){
        /* the player's inventory is the game state the engine keeps (aw_state.c AW_ITEM) */
        char id[64];int32_t have;int named=0;
        folded_item_id(item,id,sizeof(id));
        if(!id[0])return 0;
        have=AW_StateGet(&aw_state,AW_ITEM,id);
        if(count<0)count=(int32_t)(uint16_t)count;
        /* DBG-GOLD-TRANSACTION-LOG-75: a script's AddItem or RemoveItem names the script (a dialogue result's quest
         * reward or hand-over, a guard's fine; the console's typed line runs as a script line too; OpenMW
         * containerextensions.cpp OpAddItem, OpRemoveItem) */
        if(aw_tx_item && verb && count){
            char who[96];script_who(instance,who,sizeof(who));
            AW_TxCause("%s %ld by %s",verb==1?"AddItem":"RemoveItem",(long)count,who);named=1;
        }
        if(verb==1 && count){AW_StateSet(&aw_state,AW_ITEM,id,have+count);item_notice(id,count,1);}
        else if(verb==2 && count){
            AW_StateSet(&aw_state,AW_ITEM,id,have>count?have-count:0);
            if(have>0)item_notice(id,have>count?count:have,0);   /* only what was removed (numRemoved > 0) */
        }
        /* only the words it gave: in 5b550223b this end ran for every call, a GetItemCount or a count of 0 included,
         * and inside a dialogue result or a service that ended the outer words before its own change was logged */
        if(named)AW_TX_CAUSE_END();
        return AW_StateGet(&aw_state,AW_ITEM,id);
    }
    if(verb==1)return AW_ActorAddItem(a,item,count);
    if(verb==2)return AW_ActorRemoveItem(a,item,count);
    return AW_ActorItemCount(a,item);
}
/* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68 (v0.0.70, aw_spellstore.h): AddSpell and RemoveSpell go through the
 * always-active spells, so an ability, disease, blight or curse acts on the stats while it is in the list (OpenMW 0.53
 * statsextensions.cpp OpAddSpell / OpRemoveSpell -> Spells::add / remove, activespells.cpp update); the player's
 * changes go back to the sheet and the edict */
static int32_t host_spell(int instance,int target,int verb,int spell){
    edict_t *e;aw_actor_t *a=actor_of(instance,target,&e);
    actor_calls++;
    if(!a){actor_misses++;return 0;}
    if(verb==1 || verb==2){
        int ok=verb==1?AW_SpellStoreAdd(a,spell):AW_SpellStoreRemove(a,spell);
        if(a->reference==AW_ACTOR_PLAYER_REF)player_store(a);
        else if(e)fx_edict_keep(a->reference,e);   /* its per-second effects tick while its edict is loaded */
        AW_MwvmStateChanged();
        return ok;
    }
    if(verb==AWM_SPELL_COMMON_DISEASE)return AW_ActorHasSpellType(a,3);   /* ASPT type 3: a common disease */
    if(verb==AWM_SPELL_BLIGHT_DISEASE)return AW_ActorHasSpellType(a,2);   /* ASPT type 2: a blight disease */
    return AW_ActorHasSpell(a,spell);
}
/* --- the fight orders (MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68, slice 2). OpenMW 0.51 aiextensions.cpp OpStartCombat ->
 * mechanicsmanagerimp.cpp startCombat stacks an AiCombat package on the actor, which stays until StopCombat, the
 * actor's death or its target's (aicombat.cpp). Here the order is kept on the actor's record (aw_actorstate.h
 * AWL_COMBAT and fight_ref: whom it fights), saved with it, and a fight slot holds the actor while it can fight: when
 * the order is given, or once a second after it (fight_orders) when the actor and its target are loaded near the
 * player and a slot is free. So a StartCombat on an actor that is not loaded, or past the slots, is taken up later
 * instead of lost. The sheet is read from disk only for a fight that can start
 * (STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68). --- */
int AW_CombatSlotsFree(void);   /* aw_combat.c; declared here: aw_combat.h is keyed by the CHIM world stage */
extern void (*aw_combat_calmed)(void);   /* aw_combat.c, as above */
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: what starts the next fight, for the combat layer's console line of every move into
 * combat (aw_combat.c, as above; NULL clears it). combat_cause names the script whose StartCombat orders it and the
 * references (script_cause, set at the host's start; NULL in a test that cuts these functions out) */
void AW_CombatEngageCause(const char *cause);
static void (*combat_cause)(int instance,const aw_actor_t *a);
static unsigned long orders_kept,orders_taken,orders_dropped;   /* given without a fight starting; taken up; ended unfought */
static unsigned long pchit_blows,pchit_set,pchit_unnamed;static int pchit_count;   /* OnPCHitMe (pc_hit, below) */
static int orders_live,orders_cursor;static float orders_clock;
static void order_set(aw_actor_t *a,uint32_t target){if(a && target){AW_ActorOrder(a,target);orders_live=1;}}
/* A (its edict E) starts its fight now: against the player (O NULL), or against the actor O (record B), each with its
 * own sheet; the one attacked takes its attacker as its order unless it holds one. 1 fighting; 0 not now (no slot for
 * it, or the combat layer said no: the order waits) or never (no fight sheet: the order ends). */
static int fight_start(aw_actor_t *a,edict_t *e,edict_t *o,aw_actor_t *b){
    aw_fighter_t sheet,other_sheet;eval_t *v,*w;int mod[2];
    if(!a || !e || e->free || e==sv_player || (a->flags&AWL_DEAD) || (o && (!b || o==e || o->free)))return 0;
    /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 (the classic calm, activespells.cpp 357-363): an order on one under its own kind's
     * Calm would be stopped at the next update; it ends here instead of starting a fight for one frame */
    if(ai_effects_of(a,mod)&AW_AI_FX_CALM){AW_ActorOrder(a,0);calm_orders++;return 0;}
    if(AW_CombatSlotsFree()<(AW_CombatFighter(e)?0:1)+(o && !AW_CombatFighter(o)?1:0))return 0;
    v=field_source(e);
    if(!v || !v->string || !AW_CombatActorLoad(pr_strings+v->string,&sheet)){AW_ActorOrder(a,0);orders_dropped++;return 0;}
    to_fighter(a,&sheet);
    if(!o)return AW_CombatEngage(e,&sheet,NULL);
    w=field_source(o);
    if(!w || !w->string || !AW_CombatActorLoad(pr_strings+w->string,&other_sheet)){
        AW_ActorOrder(a,0);orders_dropped++;combat_refused++;return 0;}
    to_fighter(b,&other_sheet);
    if(!AW_CombatEngageAgainst(e,&sheet,o,&other_sheet))return 0;
    if(!(b->flags&AWL_COMBAT))order_set(b,a->reference);
    return 1;
}
/* the one way a fight is ordered: the order on A's record first, then the fight when it can start now. 1 fighting,
 * 0 the order waits (or ended in fight_start) */
static int fight_order(aw_actor_t *a,edict_t *e,edict_t *o,aw_actor_t *b){
    order_set(a,o?b->reference:AW_ACTOR_PLAYER_REF);
    if(e && fight_start(a,e,o,b)){combat_starts++;if(o)combat_between++;return 1;}
    if(a->flags&AWL_COMBAT)orders_kept++;
    return 0;
}
static int is_actor(const edict_t *e);
int AW_ObjectDisabled(unsigned int reference);
#define ORDERS_PASS 32          /* orders looked at in one pass (a second); more go on in the next */
/* once a second while any record holds an order: the orders whose actor is loaded, alive, not disabled and not fighting,
 * within the actors' processing range (7168 original units) of the player, and whose target is here and alive, start
 * their fights, the nearest first, while a slot is free. An order whose target died ends. One walk of the records
 * (a flag test each) and one of the edicts, nothing while no record holds an order. */
static void fight_orders(float dt){
    uint32_t refs[ORDERS_PASS],targets[ORDERS_PASS];edict_t *who[ORDERS_PASS],*whom[ORDERS_PASS];float away[ORDERS_PASS];
    int i,k,n,from,ready=0;float range=7168*AW_MOVE_UNIT_SCALE;aw_actor_t *a,*b;
    if(!orders_live)return;
    orders_clock+=dt;if(orders_clock<1)return;orders_clock=0;
    if(!sv_player || !AW_MwscriptActors() || !Cvar_VariableValue("aw_combat"))return;   /* dbg combat off: no fights */
    from=orders_cursor;
    n=AW_ActorOrders(&orders_cursor,refs,targets,ORDERS_PASS);
    if(!n){if(!from)orders_live=0;return;}
    for(k=0;k<n;k++){who[k]=whom[k]=NULL;away[k]=-1;}
    for(i=1;i<sv.num_edicts;i++){
        edict_t *x=EDICT_NUM(i);uint32_t r;
        if(x->free || x==sv_player || !(r=ref_of_edict(x)))continue;
        for(k=0;k<n;k++){if(refs[k]==r)who[k]=x;if(targets[k]==r)whom[k]=x;}
    }
    for(k=0;k<n;k++){
        edict_t *e=who[k];vec3_t d;
        if(targets[k]!=AW_ACTOR_PLAYER_REF){
            b=AW_ActorGet(targets[k],AW_ACTOR_NONE,0);
            if(b && (b->flags&AWL_DEAD)){
                if((a=AW_ActorGet(refs[k],AW_ACTOR_NONE,0))!=NULL)AW_ActorOrder(a,0);
                orders_dropped++;continue;
            }
            if(!whom[k] || !is_actor(whom[k]) || AW_ActorIsDead(whom[k]))continue;
        }else if(sv_player->v.health<=0)continue;
        if(!e || !is_actor(e) || AW_ActorIsDead(e) || AW_CombatFighter(e) || AW_ObjectDisabled(refs[k]))continue;
        VectorSubtract(e->v.origin,sv_player->v.origin,d);
        if(DotProduct(d,d)>range*range)continue;
        away[k]=DotProduct(d,d);ready++;
    }
    while(ready>0 && AW_CombatSlotsFree()>0){
        int best=-1;
        for(k=0;k<n;k++)if(away[k]>=0 && (best<0 || away[k]<away[best]))best=k;
        if(best<0)break;
        away[best]=-1;ready--;
        a=record_of_edict(who[best]);b=whom[best]?record_of_edict(whom[best]):NULL;
        if(!a || !(a->flags&AWL_COMBAT) || (whom[best] && !b))continue;
        AW_CombatEngageCause("a kept StartCombat order, taken up now");   /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72 */
        if(fight_start(a,who[best],whom[best],b)){orders_taken++;combat_starts++;if(whom[best])combat_between++;}
        AW_CombatEngageCause(NULL);
    }
}
/* DBG-COMBAT-CALM-LEAVES-HOSTILE-MARK-68: `dbg combat calm` and `dbg combat off` end every order too (aw_combat.c) */
static void orders_calmed(void){if(AW_MwscriptActors() && AW_ActorOrdersEnd())AW_MwvmStateChanged();}
static void host_combat(int instance,int target,int verb,int other){
    edict_t *e;aw_actor_t *a=actor_of(instance,target,&e);
    actor_calls++;
    if(!a || e==sv_player){actor_misses++;return;}
    if(verb==0){
        /* StartCombat: not when either is dead (OpenMW). The actor itself need not be loaded: its order is kept */
        if((a->flags&AWL_DEAD))return;
        if(other!=AW_MWVM_PLAYER){
            /* COMBAT-ACTOR-VS-ACTOR-62 (v0.0.63): StartCombat on another actor (OpenMW mechanicsmanagerimp.cpp
             * startCombat): both fight each other, each with its own sheet; the other one only when it has an entity
             * here and is alive (OpStartCombat finds its target in the active cells only) */
            vec3_t at;int n=locate(instance,other,at);edict_t *o=n>0?edict_of(n):NULL;aw_actor_t *b;
            if(!o || o==e || o==sv_player || !(b=record_of_edict(o)) || b==a || (b->flags&AWL_DEAD)){combat_refused++;return;}
            if(combat_cause)combat_cause(instance,a);   /* the console's word on it (HEART-SWINGS-AFTER-DAGOTH-DEAD-72) */
            fight_order(a,e,o,b);AW_CombatEngageCause(NULL);
            return;
        }
        if(!sv_player || sv_player->v.health<=0)return;
        if(combat_cause)combat_cause(instance,a);
        fight_order(a,e,NULL,NULL);AW_CombatEngageCause(NULL);
        return;
    }
    AW_ActorOrder(a,0);
    if(!e)return;      /* not loaded: no fight to end; its order is gone */
    if(aw_mwscript_combat_end){aw_mwscript_combat_end(e);combat_stops++;}
    else Con_DPrintf("MWScript: StopCombat waits for the combat layer's per-actor end.\n");
}
/* GYM-MENU-SPAR-PICKER-75: StartCombat and StopCombat on the player for the actor of edict E, from code (the stats gym's
 * spar, aw_gym.c): the script functions' own path above, host_combat's: the order on the actor's record (kept until a
 * StopCombat, its death or the player's, and taken up again once a second while it is not fighting: fight_orders), then
 * its fight when it can start now; CAUSE names it on the combat layer's line of the move into combat. 1 fighting; 0 not
 * now (no record, dead, the player dead, no free slot: the order waits). The stop: the order ended, then the fight.
 * Declared by their callers: the headers they would go in are keyed by the CHIM world stage. */
int AW_MwscriptStartCombat(edict_t *e,const char *cause);
int AW_MwscriptStartCombat(edict_t *e,const char *cause){
    aw_actor_t *a=e && !e->free && e!=sv_player?record_of_edict(e):NULL;int ok;
    if(!a || (a->flags&AWL_DEAD) || !sv_player || sv_player->v.health<=0)return 0;
    AW_CombatEngageCause(cause);
    ok=fight_order(a,e,NULL,NULL);AW_CombatEngageCause(NULL);
    return ok;
}
void AW_MwscriptStopCombat(edict_t *e);
void AW_MwscriptStopCombat(edict_t *e){
    aw_actor_t *a=e && !e->free && e!=sv_player?record_of_edict(e):NULL;
    if(a)AW_ActorOrder(a,0);
    if(e && !e->free && aw_mwscript_combat_end){aw_mwscript_combat_end(e);combat_stops++;}
}
static int32_t host_dead_count(int actor){return AW_MwscriptActors()?AW_ActorDeadCount(actor):0;}
/* AIWander's arguments as OpenMW's OpAiWander reads them: range, duration, time; then, if there are more, the
 * first is an idle chance the game never used (dropped), up to eight idle chances (Idle2..Idle9; any given makes the
 * package repeat), and a last explicit repeat flag */
static void host_wander(int instance,int target,const int32_t *values,int count){
    edict_t *e;aw_actor_t *a=actor_of(instance,target,&e);unsigned char idle[8];int i,repeat=0,n;
    actor_calls++;
    if(!e || e==sv_player){actor_misses++;return;}
    (void)a;
    memset(idle,0,sizeof(idle));
    n=count-4;           /* after range, duration, time and the unused chance */
    for(i=0;i<8 && i<n;i++){int32_t c=values[4+i];idle[i]=(unsigned char)(c<0?0:c>100?100:c);repeat=1;}
    if(n>8)repeat=values[12]!=0;
    if(aw_mwscript_wander){aw_mwscript_wander(e,values[0],values[1],values[2],idle,repeat);wanders++;}
    else Con_DPrintf("MWScript: AIWander waits for the ambient tables.\n");
}
/* GetCurrentAIPackage and GetAIPackageDone (rules from OpenMW apps/openmw/mwscript/aiextensions.cpp
 * OpGetCurrentAIPackage, OpGetAiPackageDone): the actor's package by the ambient tables; a dead actor has none
 * (-1); no actor, the player or no ambient tables: -1 and not done */
static unsigned long ai_queries;
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: an actor's death as the game keeps it (OpenMW 0.51 aiextensions.cpp
 * OpGetCurrentAIPackage reads CreatureStats isDead, never a world entity's field): its record's dead flag (A, when it has
 * one; an actor with no entity here has only it), else aw_actorhealth.c AW_ActorIsDead, the one reading of it
 * (ACTOR-HEALTH-STATES-74: a fight's body, its record, a body placed dead; the player by his health). Never the
 * entity's health: a resident's edict carries none (world.qc aw_npc sets no health), so every living resident read
 * as dead: GetCurrentAIPackage gave -1 to Mehra Milo's own script while she travelled and after, and the second
 * step of the main quest never came. */
static int actor_dead(const aw_actor_t *a,edict_t *e){
    if(a && (a->flags&AWL_DEAD))return 1;
    return AW_ActorIsDead(e);
}
/* the same for an edict with no instance at hand (its record found by its reference, not made) */
int AW_MwscriptEdictDead(edict_t *e){return AW_ActorIsDead(e);}
static int32_t host_ai_package(int instance,int target,int verb){
    edict_t *e;aw_actor_t *a=actor_of(instance,target,&e);int done=0,current;
    ai_queries++;
    if(!e || e==sv_player || !aw_mwscript_ai_package)return verb?0:-1;
    current=aw_mwscript_ai_package(e,&done);
    if(verb)return done?1:0;
    if(actor_dead(a,e))return -1;
    return current;
}
int AW_MwscriptSpeedAttribute(struct edict_s *e){
    int row;aw_actor_t *a;uint32_t ref;eval_t *v;
    if(!e || !AW_MwscriptActors())return -1;
    if(e==sv_player)return (int)AW_ActorStat(player_record(),AWA_ATTRIBUTE+4);
    v=field_ref(e);ref=v && v->_float>0?(uint32_t)v->_float:0;
    if((row=row_of_edict(e))==AW_ACTOR_NONE)return -1;
    a=ref?AW_ActorGet(ref,row,0):NULL;
    if(a)return (int)AW_ActorStat(a,AWA_ATTRIBUTE+4);
    {aw_actor_base_t b;return AW_ActorBase(row,&b)?b.attributes[4]:-1;}
}
/* The drawn weapon's type for the animation's stance (aw_animpick.h): the record's weapon entry; found once per
 * engagement (the record is a binary search on disk). */
int AW_MwscriptWeaponType(struct edict_s *e){
    int row;
    if(!e || e==sv_player || !AW_MwscriptActors() || (row=row_of_edict(e))==AW_ACTOR_NONE)return -1;
    return AW_ActorWeaponType(row);
}
/* CREATURE-NIXHOUND-HUMAN-MOVES-67: 1 when E's record is a creature that is not two-legged (CREA flag 0x01 off), 0 a
 * person, a two-legged creature or no record. The original gives the shared humanoid animations to a two-legged
 * creature alone, so such a creature plays only its own files (aw_animkit.c own_groups_only). Asked once per actor
 * (the picker keeps it; the record is a binary search on disk). Declared where it is called (aw_animkit.c). */
int AW_MwscriptCreatureNotBiped(struct edict_s *e);
int AW_MwscriptCreatureNotBiped(struct edict_s *e){
    int row;aw_actor_base_t b;
    if(!e || e==sv_player || !AW_MwscriptActors() || (row=row_of_edict(e))==AW_ACTOR_NONE || !AW_ActorBase(row,&b))
        return 0;
    return b.kind==1 && !(b.flags&AWR_BIPEDAL);
}
/* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69: the held models of the weapon and the shield E's record has equipped, for
 * aw_items.c (its hook aw_items_held, set in AW_MwhostInit's place below): AW_ActorHeldModels of its row; -1 when the
 * record cannot say (the player, no actor table, no row, a table without the held models). Asked once at a spawn. */
static int items_held(struct edict_s *e,char weapon[AW_ACTOR_HELD_PATH],char shield[AW_ACTOR_HELD_PATH]){
    int row;
    if(!e || e==sv_player || !AW_MwscriptActors() || (row=row_of_edict(e))==AW_ACTOR_NONE)return -1;
    return AW_ActorHeldModels(row,weapon,shield);
}
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: the carriable light E's record carries, for aw_items.c (its hook aw_items_light,
 * set below): AW_ActorCarriedLight of its row and live record (a light play took away or put out is gone), the torch
 * record's radius (its light's reach is the torch's times its radius against the torch's, as the player's own light:
 * aw_torch.c AW_HeldLightRadius; the catalogue row read once a session) and the type of the weapon it fights with (-1:
 * none, its fists). 1 found, 0 it carries none, -1 the record cannot say. Asked once at a spawn and when its light
 * goes out in water. */
static int items_light(struct edict_s *e,char model[AW_ACTOR_HELD_PATH],int light[6]){
    static int torch=-1;
    uint32_t ref;int row,k;aw_actor_t *a;
    if(!e || e==sv_player || !AW_MwscriptActors() || (row=row_of_edict(e))==AW_ACTOR_NONE)return -1;
    a=(ref=ref_of_edict(e))!=0?AW_ActorGet(ref,row,0):NULL;      /* no record is made for asking */
    if((k=AW_ActorCarriedLight(a,row,model,&light[0],&light[2],&light[3],&light[4]))<=0)return k;
    if(torch<0){
        aw_inventory_item_t t;
        torch=AW_InventoryRead("torch",&t) && (t.flags&AW_INV_LIGHT)?t.light_radius:0;
    }
    light[1]=torch;light[5]=AW_ActorWeaponType(row);
    return 1;
}
/* its light put out in water: one fewer in its record, as the original removes the held light (OpenMW 0.51+
 * apps/openmw/mwmechanics/actors.cpp updateEquippedLight 1137-1146, NPCs and the player alike); the count left, -1 when
 * the record cannot be changed */
static int items_light_out(struct edict_s *e,int item){
    aw_actor_t *a=record_of_edict(e);
    if(!a || item<0)return -1;
    AW_ActorRemoveItem(a,item,1);
    return AW_ActorItemCount(a,item);
}
/* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 (v0.0.72): the item rows of the weapon and the shield E's record has equipped
 * and how many of each its live record has now, for aw_items.c (its hook aw_items_held_rows, set below; asked once at
 * a spawn, beside items_held): no live record = its base list's, every one there. -1 when the record cannot say. */
static int items_held_rows(struct edict_s *e,int rows[2],int left[2]){
    int row,got,k;uint32_t ref;aw_actor_t *a;
    if(!e || e==sv_player || !AW_MwscriptActors() || (row=row_of_edict(e))==AW_ACTOR_NONE)return -1;
    if((got=AW_ActorHeldRows(row,rows))<0)return -1;
    a=(ref=ref_of_edict(e))!=0?AW_ActorGet(ref,row,0):NULL;      /* no record is made for asking */
    for(k=0;k<2;k++)left[k]=rows[k]<0 || !a?1:AW_ActorItemCount(a,rows[k]);
    return got;
}
/* every change of a live record's items (aw_actorstate.c aw_actor_item_changed, set below): an item an actor of the
 * level holds (one bit test for any other) reaches that actor's held set and light at once (aw_items.c
 * AW_ItemsRecordChanged): a take from its body, a steal, a trade, a script's RemoveItem. The player's own record has its
 * own body (aw_view.c). */
void AW_ItemsRecordChanged(struct edict_s *actor,int item,int left);   /* aw_items.c, declared there */
int AW_ItemsHoldsRow(int item);                                        /* aw_items.c, declared there */
/* NPC-PARTS-RUNTIME-59 step S3 (v0.0.72): method 2 of the body (aw_npc_parts.c, declared there): a record's change of
 * what it carries reaches its body, which is looked at again (its worn items taken: drawn from parts) */
int AW_NpcBodyWatching(void);
void AW_NpcBodyRecordChanged(struct edict_s *e);
extern unsigned long (*aw_npc_body_ref)(struct edict_s *e);
extern int (*aw_npc_body_taken)(struct edict_s *e,const char *const *ids,int n,unsigned long *gone);
static void actor_item_changed(const aw_actor_t *a,int item){
    int n,held,dressed;edict_t *e;aw_item_t it;
    if(!a || a->reference==AW_ACTOR_PLAYER_REF || !sv.active)return;
    held=AW_ItemsHoldsRow(item);
    /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): armour or clothing given or taken may change what a fighter wears (its set
     * is put on again, aw_actorstate.h AW_ActorWornSlots): its sheet takes the set at its next think (aw_combat.c
     * worn_bound). One item row read; the actor looked up only for such a thing. */
    dressed=AW_ActorItem(item,&it) && (it.kind==AWK_ARMOR || it.kind==AWK_CLOTHING);
    if(!held && !dressed && !AW_NpcBodyWatching())return;   /* one bit test for any item no actor holds, one flag */
    if((n=edict_of_ref(a->reference))<=0 || !(e=edict_of(n)))return;
    if(dressed)(void)AW_CombatWornAgain(e);
    if(!held && !AW_NpcBodyWatching())return;
    if(held)AW_ItemsRecordChanged(e,item,AW_ActorItemCount(a,item));
    AW_NpcBodyRecordChanged(e);
}
/* method 2's two questions about an actor's record: its placed reference, and which of its worn items (IDS, its recipe's)
 * its own changes took. Asked once for every actor that shows (the default method since v0.0.72-dev2), so the live
 * record is found by its reference alone, in the pool held in memory: no actor table row is looked up, and no record is
 * made for asking (none: nothing taken) */
static unsigned long npc_body_ref(struct edict_s *e){return e && e!=sv_player?(unsigned long)ref_of_edict(e):0;}
static int npc_body_taken(struct edict_s *e,const char *const *ids,int n,unsigned long *gone){
    uint32_t ref;
    if(gone)*gone=0;
    if(!e || e==sv_player || !AW_MwscriptActors() || !(ref=ref_of_edict(e)))return 0;
    return AW_ActorItemsTaken(AW_ActorGet(ref,AW_ACTOR_NONE,0),ids,n,gone);
}
/* CORPSE-WEAPON-GONE-AFTER-FIGHT-69 (v0.0.72): E died in a fight with its held set in its hands (ARMED 1) or not (aw_combat.c,
 * its hook aw_combat_died_armed, set below): kept on its record (AWL_DIED_ARMED, saved with it), so its body holds the
 * set when its place is loaded again; and asked when a saved death is laid down (aw_combat_lay_armed) */
static void died_armed(struct edict_s *e,int armed){
    aw_actor_t *a=record_of_edict(e);
    if(!a)return;
    if(armed){a->flags|=AWL_DIED_ARMED;AW_ActorMarkChanged(a);}
    else a->flags&=~AWL_DIED_ARMED;
}
/* MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76 (aw_combat.c aw_combat_saved_death): the body of a saved death takes the death
 * on its record as the save had it (aw_actorhealth.c AW_ActorSavedDeath: no OnDeath, no death report); a record that
 * had lost it (a save of other game data) says so on the console, one line per body at that load */
static unsigned long saved_deaths_restored;
static int saved_death(struct edict_s *e){
    if(AW_ActorSavedDeath(e)!=1)return 0;
    saved_deaths_restored++;
    Con_Printf("actors: %s (ref %lu): its record had lost its death (a save of other game data): dead as saved, no "
               "OnDeath (%lu so far)\n",e->v.netname?pr_strings+e->v.netname:"?",(unsigned long)ref_of_edict(e),
               saved_deaths_restored);
    return 1;
}
static int lay_armed(struct edict_s *e){
    int row;uint32_t ref;aw_actor_t *a;
    if(!e || e==sv_player || !AW_MwscriptActors() || !(ref=ref_of_edict(e)) || (row=row_of_edict(e))==AW_ACTOR_NONE)return 0;
    a=AW_ActorGet(ref,row,0);
    return a && (a->flags&AWL_DIED_ARMED);
}
/* Once a frame while anyone fights: the fighters' health and deaths reach their records (the dead count, OnDeath),
 * and the scripts that read actors wake (AW_MwvmStateChanged). */
static int compare_edicts(const void *a,const void *b){
    const edict_t *x=*(edict_t *const *)a,*y=*(edict_t *const *)b;return x<y?-1:x>y;
}
/* ENCHANTING-61: a fighter dead in its slot whose record did not know it yet. A death that left no hostile of the
 * player (a guard's blow on the last one, a fight between two actors) left AW_CombatHostiles at 0 and no frame carried
 * it to the record: no AW_ActorKill, so no Soultrap at the death (aw_mwhost.c actor_killed; in play 2026-12-11 a
 * mudcrab under the player's Soultrap, killed by a Seyda Neen guard 30 s into the 60, filled no gem). Its check here
 * (fights_dead_unread) covered the deaths only: a fight between two actors that both lived carried no blow to their
 * records at all (ACTOR-HEALTH-STATES-74 H1). Since v0.0.74 every fight is carried every frame, whoever it is against,
 * and a death reaches the record at once (aw_combat.c actor_died). OpenMW 0.53 actors.cpp: every actor's death is
 * handled in its own frame, whoever fights. */
static void actors_from_fights(void){
    int i,n;edict_t *e,*fighting[AW_COMBAT_FIGHTERS_MAX];const aw_fighter_t *f;
    /* every fight slot, whoever it fights: the player, another actor (ACTOR-HEALTH-STATES-74 H1: before v0.0.74 only
     * while one fought the player, an actor that cannot fight held a slot, HEART-SWINGS-AFTER-DAGOTH-DEAD-72, or a death
     * was unread, ENCHANTING-61), so a guard's fight with a creature reaches both records; no slot in use: nothing */
    if(!AW_ActorStateReady())return;
    /* MWSCRIPT-TICK-SHARE-66: the fight slots' edicts (in edict order, as the scan met them), not every edict */
    n=AW_CombatFighterEdicts(fighting,AW_COMBAT_FIGHTERS_MAX);
    qsort(fighting,(size_t)n,sizeof(fighting[0]),compare_edicts);
    for(i=0;i<n;i++){
        e=fighting[i];if(e->free || !(f=AW_CombatFighter(e)))continue;
        AW_ActorSheetWhy("frame");AW_ActorSheetStore(e,f);   /* changed: kept and the scripts told (aw_actorhealth.c) */
    }
}

/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: script instance INSTANCE named for the console's lines (the rest's end line, dbg
 * events): "global script ID" (a global script; "... on reference R" when it runs on one, a dialogue result's), "script
 * ID on reference R" (a reference's own), "the engine" (no instance). Read only when a line asks for it. */
static void script_who(int instance,char *out,int capacity){
    aw_mwvm_instance_t *in=instance>=0?AW_MwvmInstance(instance):NULL;char name[40];int s;
    if(!in || !(in->flags&AWI_USED)){snprintf(out,capacity,"the engine");return;}
    if((s=AW_MwvmScriptName(in->script))<0 || !read_string(s,name,sizeof(name)))strcpy(name,"?");
    if(!(in->flags&AWI_GLOBAL))snprintf(out,capacity,"script %s on reference %lu",name,(unsigned long)in->reference);
    else if(in->reference)snprintf(out,capacity,"global script %s on reference %lu",name,(unsigned long)in->reference);
    else snprintf(out,capacity,"global script %s",name);
}
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_events.h; NULL while dbg events attack is off): an actor placed by a script's
 * PlaceAtPC or PlaceAtMe (place_call) or by the rest's wilderness roll (rest_creature), so an attack names its placer */
void (*aw_event_placed)(unsigned long reference,const char *id,const char *who,const char *verb);
/* --- MessageBox (aw_msgbox.c shows it): the text and the buttons read from the file's strings --- */
static void host_message(int instance,int text,const float *numbers,int number,const unsigned char *buttons,int count){
    static char format[AW_MSGBOX_TEXT],shown[AW_MSGBOX_TEXT],labels[AW_MSGBOX_BUTTONS][AW_MSGBOX_LABEL];
    const char *list[AW_MSGBOX_BUTTONS];int i;
    if(!read_string(text,format,sizeof(format)))return;
    AW_MsgBoxFormat(shown,sizeof(shown),format,numbers,number);
    if(count>AW_MSGBOX_BUTTONS)count=AW_MSGBOX_BUTTONS;
    for(i=0;i<count;i++){
        if(!read_string((buttons[2*i]<<8)|buttons[2*i+1],labels[i],sizeof(labels[i])))labels[i][0]=0;
        list[i]=labels[i];
    }
    /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: dbg events box names the script that raised it */
    if(aw_event_box){char who[96];script_who(instance,who,sizeof(who));AW_MsgBoxRaisedBy(who);}
    AW_MsgBoxShow(shown,list,count);
}
static int host_button(int instance){(void)instance;return AW_MsgBoxPressed();}

/* --- the world and cell lookups (v0.0.54) --- */
/* The player's cell, worked out once a frame in AW_MwscriptTick: outdoors the grid cell of the player's position in
 * the game's coordinates (8192 game units a cell), in a room its stable number (worldspawn _aw_cell_int). A change
 * moves the state generation, so the quiet scripts that ask GetPCCell run again. */
static int pc_kind,pc_x,pc_y;
static long map_room;                /* the loaded room's stable number, 0 outdoors (attach_map) */
static float room_shift[3];          /* a room map's local position = game position / 4 + this (attach_map) */
static int host_player_cell(int *x,int *y){*x=pc_x;*y=pc_y;return pc_kind;}
/* GETWATERLEVEL-COLUMN-NOT-ROOM-67 (v0.0.68): the loaded room's water as the scripts read it, looked up in the script
 * file's WATR rows once per map (water_room_attach; aw_water.h): WATER_TABLE 1 when the file has the rows (an older
 * file: 0, and GetWaterLevel finds the water in the player's column as before), ROOM_WATER 1 when the room's cell has
 * the water flag, ROOM_WATER_LEVEL then its level in the original's units. */
static int water_table,room_water;
static float room_water_level,room_water_record;
static unsigned long water_reads,water_column_reads,water_rooms_found,water_rooms_dry;
/* MWSCRIPT-WATER-LEVEL-STATIC-67 (v0.0.68): SetWaterLevel and ModWaterLevel move the room's level; it is kept as the
 * room's named fact of the world change list ("amiwind:water:<number>", the float's bits: saved and loaded with the
 * list, cleared by New Game with it), read back at every attach of the room, and the room world's water plane follows
 * (aw_water.c). */
static unsigned long water_sets,water_refused_outside,water_refused_dry,water_restored,water_fact_full;
static void water_room_attach(void){
    uint32_t off,rows,bytes;
    room_water=0;room_water_level=room_water_record=0;water_table=0;
    if(!resident || !AW_MwvmSection("WATR",&off,&rows,&bytes) || off+bytes>resident_bytes ||
       (unsigned long)AW_WATER_ROW_BYTES*rows>bytes)return;
    water_table=1;
    if(!map_room)return;
    room_water=AW_WaterRow(resident+off,rows,(unsigned long)map_room,&room_water_level);
    if(room_water)water_rooms_found++;else water_rooms_dry++;
    room_water_record=room_water_level;
    if(room_water){
        char id[32];int32_t kept;
        AW_WaterFactId(id,(unsigned long)map_room);
        if(AW_LedgerFact(&aw_ledger,id,&kept)){room_water_level=AW_WaterFactLevel((long)kept);water_restored++;}
    }
}
/* After the map's attach (its shift known): the room world's water plane found, and put at the room's level (map
 * units: a quarter scale plus the room's shift). A room at its record's level changes nothing. */
/* ACTOR-DROWNING-NOT-CARRIED-67 (aw_drown.c): 1 while the loaded map is a room whose cell has the water flag */
int AW_MwscriptRoomWater(void){return water_table && map_room && room_water;}
/* AWPOINT-FOLLOWGROUND-77: the loaded room's water surface in its map's own units (the level its scripts set included,
 * as the plane is put): 1 and *Z when its cell has the water flag, else 0 */
int AW_MwscriptRoomWaterZ(float *z){
    if(!AW_MwscriptRoomWater())return 0;
    if(z)*z=room_water_level*0.25f+room_shift[2];
    return 1;
}
static void water_plane_apply(void){
    AW_WaterPlaneFind();
    if(water_table && map_room && room_water && AW_WaterPlaneMovable())
        AW_WaterPlaneSet(room_water_level*0.25f+room_shift[2]);
}
/* The loaded room map's shift (map units = game units / 4 + shift), found when the map attached; the focus box's
 * placed rows use it (aw_inventory.c). 0 outdoors or before the scripts attached this map. */
void AW_MwscriptRoomShift(float shift[3]){int i;for(i=0;i<3;i++)shift[i]=room_shift[i];}
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: LOCAL (engine units) in the original's game units by the rule GetPos uses
 * (to_game_units), for the ambient module's trace */
void AW_MwscriptGameUnits(const float local[3],float out[3]){vec3_t l;VectorCopy(local,l);to_game_units(l,out);}
/* ACTOR-PACKAGES-NOT-HELD-66: a point GAME of the original's (game units) in this map's units by the rule the scripts'
 * AITravel and AIFollow use (an outdoor map: its own origin; a room map: a quarter scale plus its shift), for the
 * records' package lists (aw_ambient.c seq_run; declared there and here, not in quakedef.h: the CHIM world stages key
 * on it) */
void AW_MwscriptLocalUnits(const float game[3],float out[3]);
void AW_MwscriptLocalUnits(const float game[3],float out[3]){
    int i;
    if(!AW_SourceToWorld(sv.name,game,out))for(i=0;i<3;i++)out[i]=game[i]/4.0f+room_shift[i];
}
static void to_game_units(const vec3_t local,float out[3]){
    int i;
    if(AW_WorldToSource(sv.name,local,out))return;            /* an outdoor map: its own origin */
    for(i=0;i<3;i++)out[i]=(local[i]-room_shift[i])*4.0f;     /* a room map: a quarter scale plus its shift */
}
static void player_cell_update(void){
    int kind=0,x=0,y=0;float at[3];
    if(sv_player){
        if(map_room){kind=2;x=(int)map_room;}
        else if(AW_WorldToSource(sv.name,sv_player->v.origin,at)){
            kind=1;x=(int)floor(at[0]/8192.0f);y=(int)floor(at[1]/8192.0f);
        }
    }
    if(kind!=pc_kind || x!=pc_x || y!=pc_y){pc_kind=kind;pc_x=x;pc_y=y;AW_MwvmStateChanged();}
    /* MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68: outdoors the scripts' grid follows the player with the original's margin
     * (half a cell plus 1,024 game units from the centre cell's middle), and its change raises CellChanged for this
     * frame's scripts (aw_mwvm.c AW_MwvmPlayerGrid, before AW_MwvmTick); a room passes none. GetPCCell's cell above
     * changes at the cell's own edge, as the player's cell does in the original. */
    AW_MwvmPlayerGrid(kind==1?at:NULL);
}
/* GetPos (rule from OpenMW apps/openmw/mwscript/transformationextensions.cpp OpGetPos: the reference's position on
 * the axis, in game units). SETPOS-MOVER-NO-ENTITY-68 (v0.0.68): a scripted mover the CHIM world draws without an
 * entity (WORLD-BUTTONS-62; the floating crates of Old Mournhold's Forgotten Sewer) reads where it stands now
 * (AW_MoverOrigin), the same position SetPos moves, never the spot its instance was attached at. */
static uint32_t transform_reference(int instance,int target);
static float host_position(int instance,int target,int axis){
    vec3_t local,now;float game[3];int n;uint32_t ref;
    if(axis<0 || axis>2)return 0.0f;
    n=locate(instance,target,local);
    if(n<=0 && (ref=transform_reference(instance,target))!=0 && AW_MoverOrigin(ref,now)){VectorCopy(now,local);n=0;}
    if(n<0)return 0.0f;
    to_game_units(local,game);
    return game[axis];
}
/* PositionCell of the player (rule from OpenMW apps/openmw/mwscript/transformationextensions.cpp OpPositionCell):
 * into a room, its map loaded the way a door loads it with the arrival the builder worked out (aw_scene.c
 * AW_SceneLoadRoom); outdoors (also a cell no interior has, as OpenMW), the coordinate teleport of dbg tp X Y Z
 * (AW_MapTeleportAt: the map that holds the point, the first surface at or below Z; the view keeps its yaw). A room
 * not on this disk, a pending load or the story's hold: nothing happens, counted. */
static unsigned long player_moves,player_moves_refused;
static int host_player_move(int instance,int kind,int map,const float *at,float yaw){
    char name[64];float source[3];int ok=0;(void)instance;
    if(kind==AWM_MOVE_OUTDOORS){source[0]=at[0];source[1]=at[1];source[2]=at[2];ok=AW_MapTeleportAt(source,1);}
    else if(kind==AWM_MOVE_ROOM && read_string(map,name,sizeof(name)))ok=AW_SceneLoadRoom(name,at,yaw);
    if(ok)player_moves++;
    else{player_moves_refused++;Con_DPrintf("MWScript: PositionCell of the player not possible here (kind %d).\n",kind);}
    return ok;
}
/* The import route: each NOTYET call is counted (aw_mwscript_status); a function carried out here by its number
 * needs no new opcode and no change of the file's format; the others are logged once and read 0.
 * v0.0.57: the player's standing (aw_pcstanding.c; rules from OpenMW apps/openmw/mwscript/statsextensions.cpp
 * OpGetPCCrimeLevel, OpSetPCCrimeLevel, OpModPCCrimeLevel, OpPCJoinFaction, OpPCRaiseRank, OpPCLowerRank,
 * OpGetPCRank, OpGetPCFacRep, OpSetPCFacRep, OpModPCFacRep, OpPcExpelled, OpPcExpell, OpPcClearExpelled, OpGetRace;
 * dialogueextensions.cpp OpGetReputation, OpSetReputation, OpModReputation). A faction not named is the target
 * actor's own (the player has none: rank -1). */
static unsigned long standing_calls,standing_misses,anim_plays,anim_misses,topics_added,cures,effects_cast;
static unsigned long pose_plays;     /* PlayGroup/LoopGroup on a placed object: its end pose (aw_objpose.c) */
static unsigned long track_plays;    /* PlayGroup on an animated object of a CHIM room: its movers (aw_trackplay.c) */
static unsigned long binks,binks_missed;   /* PlayBink: started, and absent from the build (MWSCRIPT-UNPLACED-ATTACH-62) */
static unsigned long weather_calls,weather_refused;   /* ChangeWeather and ModRegion (MWSCRIPT-COMPLETE-LANDMARK) */
static unsigned long greetings,greetings_missed,rotations,rotations_missed;
static unsigned long greetings_vanished;   /* DBG-VANISH-72: ForceGreeting calls held while the player had vanished */
static unsigned long greetings_forced,greetings_werewolf,greetings_norow;   /* script_greeting (below pc_hit) */
dfunction_t *ED_FindFunction(char *name);
/* The topics the player knows (AddTopic, v0.0.57): one bit per row of the file's TOPC section (the game's dialogue
 * topics, sorted; the names stay on disk), taken when the file loads; saved with the game. */
static unsigned char *known_topics;static int topic_rows,topic_bytes;
int AW_MwscriptTopicKnown(int row);   /* the dialogue window's question (DIALOGUE-57): 1 when row ROW is known */
int AW_MwscriptTopicKnown(int row){return row>=0 && row<topic_rows && known_topics && (known_topics[row>>3]>>(row&7)&1);}
static int topic_rows_now(void){return known_topics?topic_rows:0;}
/* The dialogue window learns a topic (a link in an answer or greeting): it joins the saved set (DIALOGUE-COMPLETE-58) */
void AW_MwscriptTopicLearn(int row);
/* a topic joins the known set: the window's learning above and AddTopic below; dbg events tells a row that was not
 * known before (DBG-GAME-EVENT-LINES-73). The save's import marks its rows with topic_mark alone: a load, no line. */
static void topic_mark(int row){known_topics[row>>3]|=(unsigned char)(1<<(row&7));}
static void topic_know(int row){
    if(aw_event_topic && !AW_MwscriptTopicKnown(row)){topic_mark(row);aw_event_topic(row);}
    else topic_mark(row);
}
void AW_MwscriptTopicLearn(int row){if(row>=0 && row<topic_rows && known_topics)topic_know(row);}
/* DBG-GAME-EVENT-LINES-73 (aw_events.h): the compiled scripts' string INDEX, and the name of TOPC row ROW (one seek and
 * two reads of the kept handle, only while dbg events prints a topic) */
int AW_MwscriptString(int index,char *out,int capacity){return out && capacity>1?read_string(index,out,capacity):0;}
int AW_MwscriptTopicName(int row,char *out,int capacity){
    uint32_t off,rows,bytes;unsigned char id[2];FILE *f=NULL;
    if(!out || capacity<2)return 0;
    out[0]=0;
    if(row<0 || row>=topic_rows || !AW_MwvmSection("TOPC",&off,&rows,&bytes) || (uint32_t)row>=rows)return 0;
    if(!str_cache_ready)string_cache_clear();
    if(!str_file){   /* the kept handle, opened as read_string opens it */
        extern int com_fopen_buffer;int got;
        com_fopen_buffer=ROW_BUFFER;got=COM_FOpenFile(FILE_NAME,&f);com_fopen_buffer=0;
        if(got<=0 || !f){if(f)fclose(f);return 0;}
        str_file=f;str_base=ftell(f);
    }
    if(fseek(str_file,str_base+(long)off+2L*(long)row,SEEK_SET) || fread(id,1,2,str_file)!=2)return 0;
    return read_string((id[0]<<8)|id[1],out,capacity);
}
/* The name hash of every TOPC row (aw_dial.c AW_DialNameHash) into OUT (at most MAX): the rows, 0 without the file's
 * topics; OUT NULL: only the number of rows. One open of the file; for the dialogue window's map from its topics to these rows, made once. */
int AW_MwscriptTopicHashes(unsigned long *out,int max);
/* DIALOGUE-OPEN-STALL-58: this read every topic's name with three seeks of its own (about 12 s for Morrowind.esm's
 * topics on the first conversation of a session, measured in FS-UAE at 32 MB Fast). Now three reads in a row: the
 * rows' string numbers, their string offsets (the slice between the lowest and the highest), the strings between the
 * first and the last of them; TOPIC_RUN bytes at most each, freed at once. Over that: the old row by row read. */
#define TOPIC_RUN (512L*1024L)
static int topic_hashes_bulk(FILE *f,long base,uint32_t off,uint32_t rows,unsigned long *out){
    uint32_t soff,srows,sbytes,r,first=0,last=0,at;unsigned char *ids=NULL,*offs=NULL,*text=NULL;
    int lo=-1,hi=-1,ok=0,s,n;long span;
    if(!AW_MwvmSection("STRS",&soff,&srows,&sbytes) || 2L*(long)rows>TOPIC_RUN ||
       !(ids=(unsigned char *)AW_TryMalloc(2*(size_t)rows)))return 0;
    if(fseek(f,base+(long)off,SEEK_SET) || fread(ids,1,2*(size_t)rows,f)!=2*(size_t)rows)goto done;
    for(r=0;r<rows;r++){s=(ids[2*r]<<8)|ids[2*r+1];if(lo<0 || s<lo)lo=s;if(s>hi)hi=s;}
    if(lo<0 || (uint32_t)hi>=srows || 4L*(hi-lo+1)>TOPIC_RUN || !(offs=(unsigned char *)AW_TryMalloc(4*(size_t)(hi-lo+1))) ||
       fseek(f,base+(long)soff+4L*lo,SEEK_SET) || fread(offs,1,4*(size_t)(hi-lo+1),f)!=4*(size_t)(hi-lo+1))goto done;
    for(r=0;r<rows;r++){
        s=(ids[2*r]<<8)|ids[2*r+1];at=rd_be32(offs+4*(s-lo));
        if(!r){first=last=at;}
        if(at<first)first=at;
        if(at>last)last=at;
    }
    span=(long)(last-first)+256;
    if(span>TOPIC_RUN || !(text=(unsigned char *)AW_TryMalloc((size_t)span+1)) ||
       fseek(f,base+(long)soff+4L*(long)srows+(long)first,SEEK_SET))goto done;
    span=(long)fread(text,1,(size_t)span,f);text[span]=0;
    for(r=0;r<rows;r++){
        const char *name;
        s=(ids[2*r]<<8)|ids[2*r+1];at=rd_be32(offs+4*(s-lo))-first;
        if((long)at>=span)goto done;
        name=(const char *)text+at;
        for(n=0;(long)at+n<span && name[n] && n<255;n++);
        out[r]=AW_DialNameHash(name,n);
    }
    ok=1;
done:
    free(ids);free(offs);free(text);
    return ok;
}
int AW_MwscriptTopicHashes(unsigned long *out,int max){
    FILE *f=NULL;long base;uint32_t off,rows,bytes,r;unsigned char id[2];char name[256];int n;
    if(!out)return known_topics?topic_rows:0;              /* the rows, for the caller's array */
    if(!known_topics || topic_rows<=0 || topic_rows>max || !AW_MwvmSection("TOPC",&off,&rows,&bytes) ||
       (int)rows!=topic_rows)return 0;
    if(COM_FOpenFile(FILE_NAME,&f)<=0 || !f){if(f)fclose(f);return 0;}
    base=ftell(f);
    if(!topic_hashes_bulk(f,base,off,rows,out))
        for(r=0;r<rows;r++){
            if(fseek(f,base+(long)off+2L*(long)r,SEEK_SET) || fread(id,1,2,f)!=2){fclose(f);return 0;}
            n=read_string_from(f,base,(id[0]<<8)|id[1],name,sizeof(name));
            out[r]=AW_DialNameHash(name,n);
        }
    fclose(f);
    return (int)rows;
}
/* the greeting a talk to actor E plays (QC aw_greet: the voice table's line and the dialogue window), by the talk rule
 * (aw_talk.c: a person, alive, not hostile, something to say); 1 played, 0 the rule refuses (nothing counted) */
static int talk_greeting(edict_t *e){
    dfunction_t *greet;int self,other;aw_talk_facts_t facts;
    if(!e || e->free || e==sv_player || !sv_player || strcmp(pr_strings+e->v.classname,"aw_npc"))return 0;
    /* the talk rule without its werewolf part (NPC-WEREWOLF-TALK-OFFERED-68): that part is the use key's alone; a
     * script's greeting opens for a turned character and for a werewolf player as before (script_greeting has the
     * player's own rule, AllowWerewolfForceGreeting) */
    if(aw_can_talk){
        if(!AW_TalkFacts(e,&facts))return 0;
        facts.werewolf=facts.player_werewolf=0;
        if(!AW_TalkAllowed(&facts))return 0;
    }
    if(!(greet=ED_FindFunction("aw_greet")))return 0;
    self=pr_global_struct->self;other=pr_global_struct->other;
    pr_global_struct->self=EDICT_TO_PROG(sv_player);
    G_INT(OFS_PARM0)=EDICT_TO_PROG(e);G_INT(OFS_PARM1)=EDICT_TO_PROG(sv_player);G_FLOAT(OFS_PARM2)=0;
    PR_ExecuteProgram(greet-pr_functions);
    pr_global_struct->self=self;pr_global_struct->other=other;
    return 1;
}
/* the greeting by the talk rule alone, counted (the arrest's first try, crime_greet); a script's ForceGreeting is
 * script_greeting (below pc_hit) */
static int force_greeting(edict_t *e){
    if(talk_greeting(e)){greetings++;return 1;}
    greetings_missed++;return 0;
}
static int script_greeting(edict_t *e);
/* MW-CONSOLE-COMMANDS-62: a console line's own words (an axis, a target id) given to a host call as the string
 * indexes CONSOLE_STRING+k, never a row of the file's strings (whose count stays far below it) */
#define CONSOLE_STRING 0xFFF0
static const char *console_texts[4];
static const char *call_string(const unsigned char *strings,int nstrings,int i){
    int k;
    if(i>=nstrings)return NULL;
    k=(strings[2*i]<<8)|strings[2*i+1];
    if(k>=CONSOLE_STRING && k<CONSOLE_STRING+4)return console_texts[k-CONSOLE_STRING];
    return cached_id(k);
}
static const char *actor_faction(int instance,int target,char *out,int capacity){
    edict_t *e;aw_actor_t *a;aw_actor_base_t b;
    if(target==AW_MWVM_PLAYER || !(a=actor_of(instance,target,&e)) || a->reference==AW_ACTOR_PLAYER_REF)return NULL;
    if(!AW_ActorBase(a->base,&b) || b.faction==AW_ACTOR_NONE || !read_string(b.faction,out,capacity) || !out[0])return NULL;
    return out;
}
static int same_id(const char *a,const char *b){
    for(;*a && *b;a++,b++)if(tolower((unsigned char)*a)!=tolower((unsigned char)*b))return 0;
    return *a==*b;
}
/* RaiseRank (RAISE 1) / LowerRank on NPC record A (see AWF_RAISERANK below): the rank now, -1 nothing to change (no
 * NPC, the player, no faction, LowerRank at 0), -2 not kept */
static int npc_rank_change(aw_actor_t *a,int raise){
    aw_actor_base_t b;int now,rank;
    if(!aw_ledger_on || !a || a->reference==AW_ACTOR_PLAYER_REF || !AW_ActorBase(a->base,&b) || b.kind!=0 ||
       b.faction==AW_ACTOR_NONE)return -1;
    now=AW_LedgerRank(&aw_ledger,a->reference);
    if(raise)rank=(now>=0?now:b.rank)+1;
    else if(now==0)return -1;
    else rank=now>0?now-1:(b.rank-1>0?b.rank-1:0);
    if(rank>AW_LEDGER_RANK_TOP)rank=AW_LEDGER_RANK_TOP;
    return AW_LedgerRankSet(&aw_ledger,a->reference,rank)?rank:-2;
}
/* The rank the world change list keeps for the NPC of edict E (RaiseRank / LowerRank), -1 none: the dialogue's speaker
 * rank (aw_glut.c AW_GlutSpeaker) */
int AW_MwscriptNpcRank(edict_t *e);
int AW_MwscriptNpcRank(edict_t *e){
    eval_t *v;
    if(!e || e->free || !aw_ledger_on || !(v=field_ref(e)) || v->_float<=0)return -1;
    return AW_LedgerRank(&aw_ledger,(uint32_t)v->_float);
}
/* the dialogue window's Choice and Goodbye (aw_dialwin.c sets it while a result script runs): TEXTS NULL = Goodbye */
void (*aw_dial_result_choice)(const char **texts,int ntexts,const aw_mwcell_t *numbers,int count);
void (*aw_dial_result_clear)(void);

/* --- PositionCell of anything but the player (v0.0.62, MWSCRIPT-POSITIONCELL-ACTORS-62; the rules of OpenMW 0.51
 * apps/openmw/mwscript/transformationextensions.cpp OpPositionCell, our own code). The compiler hands x, y, z, yaw,
 * the kind (AWM_MOVE_OUTDOORS: the original's units; AWM_MOVE_ROOM: the room map's own units) and the room's stable
 * number. Into the place loaded now: the actor is put there (or, not loaded here, spawned there from its entity). Into
 * another place: its row of the world change list says where it is now (aw_actors.c AW_ActorsMoveTo); a loaded actor
 * leaves this map at the end of the frame (its script parked, its edict freed; after a conversation closes), and its
 * entity block is kept for this session. A room spawns its arrivals when it loads (room_visitors: the VISI rows, the
 * entity read from the actor's home room map, one open and two reads). Not carried yet: an actor arriving outdoors
 * while its home frame is not in the window (it stands there once its home frame joins), and an object that is no
 * actor moved across places (counted). */
static unsigned long poscells,poscells_refused,poscells_away,visitors_spawned,visitors_no_text;
static int compare_refs(const void *a,const void *b);
#define CARRIED 8
static struct {uint32_t ref;char *text;unsigned long length;} carried_text[CARRIED];static int carried_next;
#define LEAVING 16
static struct {uint32_t ref;int entity;} leaving[LEAVING];static int leaving_count;
static void edict_refs_refresh(void){
    int i;edict_t *e;eval_t *v;
    edict_ref_count=0;
    for(i=1;i<sv.num_edicts && edict_ref_count<EDICT_REFS;i++){
        e=EDICT_NUM(i);if(e->free)continue;
        v=field_ref(e);if(!v || v->_float<=0)continue;
        edict_refs[edict_ref_count].ref=(uint32_t)v->_float;edict_refs[edict_ref_count++].entity=i;
    }
    qsort(edict_refs,edict_ref_count,sizeof(edict_refs[0]),compare_refs);
}
/* an actor's entity block kept when it leaves a map this session (its home's text, or a joined frame's) */
static void carry_copy(uint32_t ref,const char *block,unsigned long length){
    int i,slot=-1;char *copy;
    if(!block || length<2 || length>16384)return;
    for(i=0;i<CARRIED;i++)if(carried_text[i].text && carried_text[i].ref==ref)slot=i;
    if(slot<0){slot=carried_next;carried_next=(carried_next+1)%CARRIED;}
    if(!(copy=(char *)AW_TryMalloc(length+1)))return;
    memcpy(copy,block,length);copy[length]=0;
    free(carried_text[slot].text);carried_text[slot].text=copy;carried_text[slot].ref=ref;carried_text[slot].length=length;
}
/* from the loaded map's entity text (a room's, a town map's) */
static void carry_text(uint32_t ref){
    const char *text=sv.worldmodel?sv.worldmodel->entities:NULL,*block;unsigned long length=0;
    if(text && (block=AW_MwvmEntityBlock(text,(unsigned long)strlen(text),ref,&length))!=NULL)carry_copy(ref,block,length);
}
static const char *carried_of(uint32_t ref,unsigned long *length){
    int i;for(i=0;i<CARRIED;i++)if(carried_text[i].text && carried_text[i].ref==ref){*length=carried_text[i].length;return carried_text[i].text;}
    return NULL;
}
/* REF's entity block from its home room map MAP (a copy, freed by the caller; NULL none): the map's header, then its
 * entity lump in one read (BSP29 and CHIM room maps alike: lump 0) */
static char *home_text(const char *map,uint32_t ref,unsigned long *length){
    char path[AW_MAP_PATH_SIZE];unsigned char head[12];FILE *f=NULL;int bytes;long at,k,n;char *lump,*copy=NULL;
    const char *block;
    AW_MapPath(map,path,sizeof(path));
    if((bytes=COM_FOpenFile(path,&f))<=0 || !f){if(f)fclose(f);return NULL;}
    at=ftell(f);
    if(fread(head,1,sizeof(head),f)!=sizeof(head)){fclose(f);return NULL;}
    k=(long)(head[4]|(head[5]<<8)|(head[6]<<16)|((unsigned long)head[7]<<24));
    n=(long)(head[8]|(head[9]<<8)|(head[10]<<16)|((unsigned long)head[11]<<24));
    if(k<0 || n<=0 || n>4L*1024L*1024L || k+n>bytes || !(lump=(char *)AW_TryMalloc((size_t)n+1))){fclose(f);return NULL;}
    if(fseek(f,at+k,SEEK_SET) || fread(lump,1,(size_t)n,f)!=(size_t)n)n=0;
    fclose(f);lump[n]=0;
    if((block=AW_MwvmEntityBlock(lump,(unsigned long)n,ref,length))!=NULL && (copy=(char *)AW_TryMalloc(*length+1))!=NULL){
        memcpy(copy,block,*length);copy[*length]=0;}
    free(lump);
    return copy;
}
/* CENSUS-INTRO-SCRIPTS-62: the census office's scripts the compiled file runs (taken off config/mwscript.json's
 * hand-written list one by one). With aw_census_legacy 1 the old hand-written opening carries them instead,
 * so they are held (AW_MwvmScriptHold): not attached, nothing happens twice. The answer per script number is kept
 * (64 rows, 512 bytes: one name read per script that is attached, from the string cache; never a scan of the file's
 * names). */
static const char *const census_scripts[]={"chargendoorentercaptain","chargendoorexit","chargendoorexitcaptain",
    "chargenfatiguebarrel","chargendoorguardtalker","chargenclassnpc","chargenstatssheet","chargen_ring_keley",
    "chargendialoguemessage",NULL};   /* the captain's hint and his locals (CAPTAIN-SCRIPT-LOCALS-NOT-KEPT-69) */
#define CENSUS_SEEN 64
static int census_seen[CENSUS_SEEN],census_is[CENSUS_SEEN],ncensus_seen;static const unsigned char *census_for;
static int census_script(int script){
    char name[40];int i;
    if(census_for!=resident){census_for=resident;ncensus_seen=0;}
    for(i=0;i<ncensus_seen;i++)if(census_seen[i]==script)return census_is[i];
    read_string(AW_MwvmScriptName(script),name,sizeof(name));
    for(i=0;census_scripts[i] && Q_strcasecmp(name,(char *)census_scripts[i]);i++);
    if(ncensus_seen<CENSUS_SEEN){census_seen[ncensus_seen]=script;census_is[ncensus_seen++]=census_scripts[i]!=NULL;}
    return census_scripts[i]!=NULL;
}
static int attach_script(uint32_t ref,int script,int flags,int entity,const float origin[3]){
    if(object_deleted(ref))return -1;   /* MWSCRIPT-SETDELETE-STOPS-66: a deleted reference runs no script (OpenMW) */
    if(script>=0 && census_script(script))AW_MwvmScriptHold(script,AW_CensusLegacy());
    return AW_MwvmAttach(ref,script,flags,entity,origin);
}
/* an arrived actor's own script, as attach_map binds this map's (the BIND rows are sorted by reference: a binary
 * search on disk, a few small reads) */
static void attach_visitor(uint32_t ref,int entity,const edict_t *e){
    FILE *f=NULL;uint32_t offset,rows,bytes;long base,low=0,high;unsigned char row[24];
    if(!AW_MwvmSection("BIND",&offset,&rows,&bytes) || !rows || COM_FOpenFile(FILE_NAME,&f)<=0 || !f){if(f)fclose(f);return;}
    base=ftell(f);high=(long)rows-1;
    while(low<=high){
        long mid=(low+high)/2;uint32_t r;
        if(fseek(f,base+(long)offset+24L*mid,SEEK_SET) || fread(row,1,24,f)!=24)break;
        r=((uint32_t)row[0]<<24)|((uint32_t)row[1]<<16)|((uint32_t)row[2]<<8)|row[3];
        if(r<ref)low=mid+1;else if(r>ref)high=mid-1;
        else{
            int k=attach_script(ref,(row[4]<<8)|row[5],((row[6]<<8)|row[7])|(map_room?AWB_INTERIOR:0),entity,e->v.origin);
            if(k>=0)attach_edicts++;else attach_refused++;
            break;
        }
    }
    fclose(f);
}
/* REF arrives here (its row says so): its entity from this session's copy, else from its home room map HOME (a string
 * index, AWM_NONE: none known); spawned, indexed and its script attached. NULL when it cannot be. */
static edict_t *visitor_arrives(uint32_t ref,int home){
    unsigned long length=0;const char *text=carried_of(ref,&length);char *read=NULL,map[64];edict_t *e;
    if(!text && home!=AWM_NONE && read_string(home,map,sizeof(map)))text=read=home_text(map,ref,&length);
    if(!text){visitors_no_text++;Con_DPrintf("PositionCell: actor %lu arrives with no entity to spawn.\n",(unsigned long)ref);
        return NULL;}
    e=AW_ActorsSpawnVisitor(text,length);
    free(read);
    if(!e)return NULL;
    edict_refs_refresh();
    attach_visitor(ref,NUM_FOR_EDICT(e),e);
    visitors_spawned++;
    return e;
}
/* aw_actors.c, when a room's actors take their rows: the VISI rows of ROOM (resident, sorted by room) */
static void room_visitors(long room){
    uint32_t off,rows,bytes,i;long moved;
    if(!resident || !room || !AW_MwvmSection("VISI",&off,&rows,&bytes) || off+bytes>resident_bytes || 12ul*rows>bytes)return;
    for(i=0;i<rows;i++){
        const unsigned char *r=resident+off+12*i;uint32_t where=rd_be32(r),ref=rd_be32(r+4);
        /* 0xFFFFFFFF: a follower of the player, in whatever room its row puts it (v0.0.62) */
        if(where!=0xFFFFFFFFu && (long)where!=room)continue;
        if(AW_ActorsMovedPlace(ref,&moved) && moved==room)visitor_arrives(ref,(r[8]<<8)|r[9]);
    }
}
/* the VISI row of (ROOM, REF): its home map, AWM_NONE none */
static int visitor_home(long room,uint32_t ref){
    uint32_t off,rows,bytes,i;
    if(!resident || !AW_MwvmSection("VISI",&off,&rows,&bytes) || off+bytes>resident_bytes || 12ul*rows>bytes)return AWM_NONE;
    for(i=0;i<rows;i++){
        const unsigned char *r=resident+off+12*i;
        if((long)rd_be32(r)==room && rd_be32(r+4)==ref)return (r[8]<<8)|r[9];
    }
    return AWM_NONE;
}
/* the actors that left this map this frame go at its end (a script that moved itself goes on to its end first), and
 * not while a conversation or a menu is open */
static void leave_now(void){
    int i,left=0;
    if(!leaving_count || host_menu_mode())return;
    for(i=0;i<leaving_count;i++){
        edict_t *e=edict_of(leaving[i].entity);eval_t *v;
        AW_MwvmDetach(leaving[i].ref);
        if(!e || e->free || !(v=field_ref(e)) || (uint32_t)v->_float!=leaving[i].ref)continue;
        AW_ActorsRemove(e);left++;
    }
    leaving_count=0;
    if(left)edict_refs_refresh();
}
static int is_actor(const edict_t *e){
    const char *c;
    if(!e || e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature");
}
/* WORLD-OBJECT-STATE-NOT-SAVED-59 (its part that was left; OpenMW 0.51
 * components/esm3/objectstate.cpp and cellref.cpp: a changed reference keeps its position, rotation and scale): an
 * object with its own entity that a script moved, turned or scaled (SetPos, SetAngle, Move, MoveWorld, Rotate,
 * RotateWorld, Position, PositionCell within its place, SetScale, ModScale) keeps where it stands, its turn and its size
 * on the world change list: its MOVED row (the place and position as aw_inventory.c AW_PlacedWhere gives them, the yaw)
 * and its pose (pitch, roll, scale; aw_ledger.h). Kept at each such call; its map's next load puts it there again
 * (poses_attach) and a saved game holds it; SetAtStart gives the place and turn back to the game data. An actor keeps
 * its place through the actor rows (aw_actors.c), the player his own. Cost: per call one search of the list and one
 * place conversion; per map load one search per edict with a reference. */
static int poses_map;
static void pose_refused(uint32_t ref){
    if(!poses_refused++)
        Con_Printf("Objects moved by scripts: the world change list could not keep %lu's place (full or no memory); "
                   "it goes back to the game data's at its map's next load. Later ones are counted (aw_placed ledger).\n",
                   (unsigned long)ref);
}
static void pose_keep(edict_t *e){
    eval_t *v,*s;uint32_t ref;aw_ledger_row_t *r;aw_ledger_extra_t *x;int at;int32_t where;float game[3];uint8_t was;
    if(!aw_ledger_on || !e || e->free || e==sv_player || is_actor(e) || !(v=field_ref(e)) ||
       !(v->_float>=1 && v->_float<=16777215.0f))return;
    ref=(uint32_t)v->_float;
    if(!AW_PlacedWhere(e->v.origin,&at,&where,game))return;     /* a map no place of the list names */
    s=GetEdictFieldValue(e,"aw_scale");
    if(!(r=AW_LedgerPut(&aw_ledger,ref)) || !(x=AW_LedgerExtra(&aw_ledger,r))){
        if(r && !r->fields)AW_LedgerTidy(&aw_ledger,ref);
        pose_refused(ref);return;
    }
    was=r->fields;r->fields|=AW_LEDGER_MOVED;
    if(!AW_LedgerPoseSet(&aw_ledger,ref,anglemod(e->v.angles[0]),anglemod(e->v.angles[2]),s && s->_float>0?s->_float:1)){
        r->fields=was;if(!was)AW_LedgerTidy(&aw_ledger,ref);   /* as it was: an earlier kept place stays */
        pose_refused(ref);return;
    }
    AW_LedgerSetPlace(&aw_ledger,r,at,where);
    VectorCopy(game,x->position);x->yaw=anglemod(e->v.angles[1]);
    poses_kept++;
}
/* SetAtStart: the place and the turn back to the game data's; a scale a script gave stays (OpenMW OpSetAtStart puts
 * the position and rotation back, not the scale) */
static void pose_restart(edict_t *e){
    eval_t *v,*s;aw_ledger_row_t *r;uint32_t ref;
    if(!aw_ledger_on || !e || e->free || !(v=field_ref(e)) || !(v->_float>=1 && v->_float<=16777215.0f))return;
    s=GetEdictFieldValue(e,"aw_scale");
    if(s && s->_float>0 && s->_float!=1){pose_keep(e);return;}
    ref=(uint32_t)v->_float;
    AW_LedgerPoseDrop(&aw_ledger,ref);
    if((r=ledger_row(ref))!=NULL && (r->fields&AW_LEDGER_MOVED)){r->fields&=~AW_LEDGER_MOVED;AW_LedgerTidy(&aw_ledger,ref);}
}
static int position_cell(int instance,int target,const aw_mwcell_t *numbers,int count){
    vec3_t at,local;int n,kind,i,here;long where;edict_t *e;uint32_t ref;float pos[3],yaw,island[3];
    if(count<6)return 0;                       /* not the compiler's carried form: stays "not yet" */
    for(i=0;i<3;i++)pos[i]=numbers[i].f;
    yaw=numbers[3].f;kind=numbers[4].i;where=numbers[5].i;
    if(target==AW_MWVM_PLAYER){                /* the compiler keeps the player's own as PLAYERMOVE */
        if(kind==AWM_MOVE_OUTDOORS && AW_MapTeleportAt(pos,1))poscells++;else poscells_refused++;
        return 1;
    }
    n=locate(instance,target,at);e=n>0?edict_of(n):NULL;
    if(e && (e->free || e==sv_player))e=NULL;
    ref=target_reference(instance,target);
    if(kind==AWM_MOVE_ROOM){here=map_room && where==map_room;for(i=0;i<3;i++)local[i]=pos[i];}
    else here=!map_room && AW_SourceToWorld(sv.name,pos,local);
    if(e && !is_actor(e)){
        /* an object that is no actor: moved within this place as Position does; across places not yet */
        if(!here){poscells_refused++;return 1;}
        VectorCopy(local,e->v.origin);e->v.angles[1]=yaw;SV_LinkEdict(e,false);pose_keep(e);poscells++;return 1;
    }
    if(here && e){
        VectorCopy(local,e->v.origin);e->v.angles[0]=e->v.angles[2]=0;e->v.angles[1]=yaw;
        e->v.velocity[0]=e->v.velocity[1]=e->v.velocity[2]=0;SV_LinkEdict(e,false);
        /* its row: where it stands now (outdoors the actor module's own island conversion) */
        if(ref && map_room)AW_ActorsMoveTo(ref,map_room,local,yaw);
        else if(ref)AW_ActorsCapture(e);
        poscells++;return 1;
    }
    if(!ref){poscells_refused++;return 1;}     /* no reference: nothing to keep it by */
    for(i=0;i<3;i++)island[i]=pos[i]*0.25f;    /* outdoors: the island's units (game units / 4) */
    if(!AW_ActorsMoveTo(ref,kind==AWM_MOVE_ROOM?where:0,kind==AWM_MOVE_ROOM?pos:island,yaw)){poscells_refused++;return 1;}
    AW_MwvmStateChanged();
    if(here){
        /* not loaded here: it arrives now (a room: its entity from its home map) */
        if(kind!=AWM_MOVE_ROOM || !visitor_arrives(ref,visitor_home(where,ref)))poscells_refused++;
        else poscells++;
        return 1;
    }
    if(e && leaving_count<LEAVING){
        carry_text(ref);
        leaving[leaving_count].ref=ref;leaving[leaving_count].entity=NUM_FOR_EDICT(e);leaving_count++;
    }
    poscells_away++;
    return 1;
}

/* --- the placing family (v0.0.62, MWSCRIPT-PLACE-OBJECTS-62; the rules of OpenMW 0.51
 * apps/openmw/mwscript/transformationextensions.cpp OpPlaceAt, OpPlaceItem, OpPlaceItemCell and mwworld/worldimp.cpp
 * safePlaceObject, our own code). The compiler hands the object's PLAC row (the id, its kind, a template reference of
 * the same record and that reference's home room map, the record's script) as the last number. PlaceAtPC / PlaceAtMe:
 * COUNT copies at DISTANCE game units in DIRECTION (0 front, 1 back, 2 left, 3 right) of the player or the reference,
 * facing as it faces; an actor takes the next direction when the way back to the reference is blocked (OpenMW: a ray
 * from the spot 30 units up to the reference 20 units up), and stands on the ground under the spot; each copy is placed
 * on its own, and since v0.0.77 a spot where a body stands is taken as blocked, a ring of spots after the four
 * directions (place_spot, SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77). PlaceItem: x, y,
 * z in the player's cell (game units), the rotation in degrees. PlaceItemCell: the place worked out by the compiler.
 * An NPC or creature is a new reference (aw_actors.h AW_ACTORS_PLACED + its row << 12 + a serial) spawned from its
 * template's entity (the loaded map's text, this session's copy, the home room map's, else the actor table's base of
 * the record), its own script attached; its row of the world change list keeps it (AW_ActorsPlacedTick spawns it again
 * where the row says). A carried item is a drop row of the list (AW_InventoryPlace), taken as any drop. */
#define PLACE_ACTOR 0
#define PLACE_ITEM 1
#define PLACE_OTHER 2            /* v0.0.62: an activator, a static, a container: from its template's entity */
#define PLACE_COPIES 16          /* the most copies one call makes (the game's calls ask for 1) */
typedef struct {int id,home,script,kind,carried,point,levelled;uint32_t template_ref;} place_row_t;
static unsigned long places,places_refused,places_away,placed_spawned,placed_no_text;
static int place_row(int row,place_row_t *out){
    uint32_t off,rows,bytes;const unsigned char *r;
    if(!resident || row<0 || !AW_MwvmSection("PLAC",&off,&rows,&bytes) || off+bytes>resident_bytes || 12ul*rows>bytes ||
       (uint32_t)row>=rows)return 0;
    r=resident+off+12*row;
    out->id=(r[0]<<8)|r[1];out->home=(r[2]<<8)|r[3];out->template_ref=rd_be32(r+4);out->script=(r[8]<<8)|r[9];
    out->kind=r[10];out->carried=r[11]&1;
    out->point=(r[11]&2)!=0;out->levelled=(r[11]&4)!=0;   /* v0.0.67 (MWSCRIPT-PLACE-OTHER-KINDS-62) */
    return out->carried;
}
/* a free key for a new placement of PLAC row ROW: 0 when the row's 4,095 are used */
static uint32_t placed_key(int row){
    uint32_t n,key;
    if(row<0 || row>255)return 0;
    for(n=1;n<=0xFFF;n++){key=AW_ACTORS_PLACED|((uint32_t)row<<12)|n;if(AW_ActorsPlacedFree(key))return key;}
    return 0;
}
/* MWSCRIPT-PLACE-ROOM-CREATURE-NOTHING-70: 1 when the entity block TEXT (N bytes, "{" .. "}") is an actor's own entity,
 * one the actor spawner takes (aw_actors.c SpawnOne: classname aw_npc or aw_creature). A room's creature is written in
 * its room map as an "aw_levelled" stand-in (a list of one the actor table rolls: TOMB-NO-CREATURES-61), which the
 * spawner refuses. */
static int actor_block(const char *text,unsigned long n){
    static const char key[]="\"classname\"";
    unsigned long i,k=sizeof(key)-1,start;
    for(i=0;i+k<=n;i++){
        if(memcmp(text+i,key,k))continue;
        for(i+=k;i<n && text[i]!='"';i++)if(text[i]=='\n' || text[i]=='}')return 0;
        for(start=++i;i<n && text[i]!='"';i++);
        if(i>=n)return 0;
        return (i-start==6 && !memcmp(text+start,"aw_npc",6)) || (i-start==11 && !memcmp(text+start,"aw_creature",11));
    }
    return 0;
}
/* the entity text a placed actor of row R spawns from, with its own reference KEY ("{" .. "}", to free; NULL none).
 * v0.0.67 (MWSCRIPT-PLACE-OTHER-KINDS-62): a levelled creature list's row gives one creature of the list rolled for KEY
 * at the player's level, kept under KEY (aw_actors.c AW_ActorsLevelledText; OpenMW 0.51 creaturelevlist.cpp), *PICKED
 * that creature record's hash (its script).
 * v0.0.70 (MWSCRIPT-PLACE-ROOM-CREATURE-NOTHING-70, MARKS-SUMMON-CARRIERS-NOT-LIVE-63): an actor's template is taken only
 * when its block is an actor's own entity; a room creature's levelled stand-in gives way to the record's base in the
 * actor table, as a template outdoors does (OpenMW 0.51 transformationextensions.cpp OpPlaceAt makes the reference from
 * the record: the Dremora Lord of the cursed shrine offerings, the dwarven ghost of the cursed coins, the ancestor ghosts
 * of Ibar-Dad, the Sleepers' ash zombie; before, the spawner refused the stand-in and nothing was made). */
static char *placed_text(const place_row_t *r,uint32_t key,unsigned long *length,unsigned *picked){
    unsigned long n=0;const char *text=NULL,*block;char *own=NULL,*out,id[64],map[64],tail[40];int t;
    if(r->levelled){
        if(read_string(r->id,id,sizeof(id)))text=own=AW_ActorsLevelledText(id,key,&n,picked);
    }else if(r->template_ref){
        const char *ents=sv.worldmodel?sv.worldmodel->entities:NULL;
        if(ents && (block=AW_MwvmEntityBlock(ents,(unsigned long)strlen(ents),r->template_ref,&n))!=NULL)text=block;
        else if((block=carried_of(r->template_ref,&n))!=NULL)text=block;
        else if(r->home!=AWM_NONE && read_string(r->home,map,sizeof(map)))text=own=home_text(map,r->template_ref,&n);
        if(text && r->kind==PLACE_ACTOR && !actor_block(text,n)){free(own);own=NULL;text=NULL;n=0;}
    }
    if(!text && read_string(r->id,id,sizeof(id)))text=own=AW_ActorsBaseText(id,&n);
    if(!text || n<2 || text[n-1]!='}' || n>16384){free(own);return NULL;}
    /* the template's own "aw_ref" stays in the text; a later key wins in ED_ParseEdict */
    t=sprintf(tail,"\n\"aw_ref\" \"%lu\"\n}",(unsigned long)key);
    if((out=(char *)AW_TryMalloc(n+(unsigned long)t+1))!=NULL){
        memcpy(out,text,n-1);memcpy(out+n-1,tail,(size_t)t+1);*length=n-1+(unsigned long)t;
    }
    free(own);
    return out;
}
/* the placed actor KEY spawned where its row puts it (here), its script attached; 1 spawned. AW_ActorsPlacedTick's
 * spawner too (a return to its place, a load). */
/* v0.0.62 (MWSCRIPT-GAP-FUNCTIONS-62): a placed object that is not an actor (an activator, a static, a container) from
 * its template's entity TEXT ("{" .. "}") where its row KEY puts it: the entity parsed, placed, its spawn function run
 * as a map load runs it (precaching allowed), linked. NULL when the text or its spawn function is missing. */
static unsigned long placed_objects;
static int edict_of_ref(uint32_t key){
    int i=entity_of_reference(key);edict_t *t=edict_of(i);
    /* MWSCRIPT-TICK-SHARE-66: the map's sorted reference table first (a binary search), checked against the edict;
     * an edict another module spawned or freed since the table was made: the scan, as before */
    if(t && !t->free && ref_of_edict(t)==key)return i;
    for(i=1;i<sv.num_edicts;i++){edict_t *x=EDICT_NUM(i);if(!x->free && ref_of_edict(x)==key)return i;}
    return 0;
}
/* a free edict without growing into the map's reserve (the Halloween scene's rule, aw_halloween.c): a placed object
 * takes no reserved slot, so a full map leaves it out (refused, counted) */
static int object_edict_free(void){
    int i;edict_t *e;
    for(i=svs.maxclients+1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free && (e->freetime<2 || sv.time-e->freetime>.5))return 1;
    }
    return sv.num_edicts<MAX_EDICTS-8;
}
static edict_t *object_spawn(const char *text,unsigned long n,uint32_t key){
    char *copy;edict_t *e;dfunction_t *func;server_state_t was=sv.state;float origin[3],angles[3];
    if(!sv.active || n<2 || !object_edict_free() || !AW_ActorsRowPlace(key,origin,angles) ||
       !(copy=(char *)AW_TryMalloc(n+1)))return NULL;
    memcpy(copy,text+1,n-1);copy[n-1]=0;
    e=ED_Alloc();
    if(!ED_ParseEdict(copy,e) || !(func=ED_FindFunction(pr_strings+e->v.classname))){free(copy);ED_Free(e);return NULL;}
    free(copy);
    VectorCopy(origin,e->v.origin);VectorCopy(angles,e->v.angles);
    pr_global_struct->self=EDICT_TO_PROG(e);
    sv.state=ss_loading;PR_ExecuteProgram(func-pr_functions);sv.state=was;
    if(e->free)return NULL;
    VectorCopy(origin,e->v.origin);SV_LinkEdict(e,false);placed_objects++;
    return e;
}
/* v0.0.67 (MWSCRIPT-PLACE-OTHER-KINDS-62): an object no map places but whose record has a script (Tribunal's
 * trapProjectile, which flies at the player and casts its spell; Bloodmoon's transformation effects): a point entity of
 * its own where its row KEY puts it, no model (no map converted the record's), not solid, under its own reference, so
 * its record's script runs on it: it moves it (SetPos), casts from it (ExplodeSpell), disables and deletes it. OpenMW
 * 0.51 OpPlaceItem makes the reference from its record. NULL when no entity is free (a full map leaves it out). */
static string_t point_class;static void *point_map;static unsigned long placed_points;
static edict_t *point_spawn(uint32_t key){
    edict_t *e;eval_t *v;float origin[3],angles[3];
    if(!sv.active || !object_edict_free() || !AW_ActorsRowPlace(key,origin,angles))return NULL;
    if(point_map!=(void *)sv.worldmodel || !point_class){
        point_class=ED_NewString("aw_placed_point")-pr_strings;point_map=(void *)sv.worldmodel;
    }
    e=ED_Alloc();
    e->v.classname=point_class;e->v.movetype=MOVETYPE_NONE;e->v.solid=SOLID_NOT;
    VectorCopy(origin,e->v.origin);VectorCopy(angles,e->v.angles);
    if((v=field_ref(e))!=NULL)v->_float=(float)key;
    SV_LinkEdict(e,false);placed_points++;
    return e;
}
/* DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74 (OpenMW 0.51 mwscript/transformationextensions.cpp 617-620: PlaceAtPC and PlaceAtMe
 * make a new reference of the record, a ManualRef, whose stats come from the record at its first use, mwclass/creature.cpp
 * 121-166 and npc.cpp 299-329; our own code): a script-made key that comes free again (a dbg spawn's slot, a summon's
 * slot, a deleted placement's key) is forgotten whole, so the next actor given the key starts as a new reference does,
 * with nothing of the last one: its row of the actors' change list (dead, moved, fight), its script's values, its live
 * record (health, magicka, fatigue, death, stats, items, spells, fight order: the record is the one authority since
 * ACTOR-HEALTH-STATES-74), its always-active spells, its effects and its items' charges (actor_forget, as a respawn), every
 * other actor's fight order against it (OpenMW mwmechanics/aicombat.cpp 131-134: a fight stops when its target does not
 * exist), what was sold to it, and on the world change list what was taken from or put into its body, its disposition,
 * its reputation, its faction rank, its row (disabled, deleted, moved) with its pose, and this map's hidden entry of it. Before, a reused
 * dbg spawn slot dropped the row and the script values only: from the 257th spawn of a session the stats gym's new
 * partner came in with the worn-out health of the slot's first one. Cost, once per key freed: two walks of the live
 * records, one of the sold list and one of this map's hidden entries, a few binary searches; nothing per frame. */
static int actor_forget(uint32_t reference);
static void key_forget(uint32_t key){
    hidden_t *h;aw_ledger_row_t *r;
    if(!key)return;
    AW_ActorsPlacedForget(key);AW_MwvmForget(key);
    (void)actor_forget(key);(void)AW_ActorOrdersAgainst(key);(void)AW_SoldForget(key);
    if(aw_ledger_on){
        (void)AW_LedgerContentDrop(&aw_ledger,key);
        AW_LedgerValueDrop(&aw_ledger,AW_LEDGER_DISPOSITIONS,key);
        reputation_forget(key);   /* MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68 */
        (void)AW_LedgerRankDrop(&aw_ledger,key);
        if((r=ledger_row(key))!=NULL){r->fields=0;AW_LedgerTidy(&aw_ledger,key);}   /* its pose goes with it */
    }
    if((h=hidden_find(key,0))!=NULL)*h=hidden[--hidden_count];
}
/* v0.0.67 (MWSCRIPT-PLACE-OTHER-KINDS-62; OpenMW 0.51 mwworld/cellstore.cpp writeReferences: a deleted reference that did
 * not come from a content file is not kept): a script-made reference (AW_ACTORS_PLACED) that SetDelete deleted leaves for
 * good after the frame's run: its edict goes, its row of the actors' change list and its deleted row of the world change
 * list are dropped (so it is not spawned again on a return or a load, not saved, and its key is free again), and
 * everything else kept under the key with them (key_forget: the next placement given the key is a new reference). Before,
 * a trap's projectile or an effect a script placed and deleted stayed as a hidden row, one more for every shot. */
static unsigned long placed_gones;
static void placed_gone(uint32_t ref){
    aw_ledger_row_t *r;int n;edict_t *e;
    if(ref<AW_ACTORS_PLACED || ref>(AW_ACTORS_PLACED|0xFFFFF) || !aw_ledger_on || !(r=ledger_row(ref)) ||
       !(r->fields&AW_LEDGER_TAKEN))return;
    ledger_show(ref);                          /* this map's hidden entry goes with the edict */
    if((n=edict_of_ref(ref))>0 && (e=edict_of(n))!=NULL && !e->free){if(is_actor(e))AW_ActorsRemove(e);else ED_Free(e);}
    key_forget(ref);                           /* its rows on both change lists, and the rest kept under the key */
    edict_refs_refresh();placed_gones++;
}
static int placed_spawn(unsigned key){
    place_row_t r;unsigned long n=0;char *text;edict_t *e;unsigned picked=0;int script;
    if(key<AW_ACTORS_PLACED || !place_row((int)((key>>12)&0xFF),&r) || r.kind==PLACE_ITEM)return 0;
    if(r.kind!=PLACE_ACTOR && edict_of_ref(key))return 1;   /* an object already here (AliveWithRef sees actors only) */
    if(r.point)e=r.kind==PLACE_ACTOR?NULL:point_spawn(key);
    else{
        if(!(text=placed_text(&r,key,&n,&picked))){placed_no_text++;return 0;}
        e=r.kind==PLACE_ACTOR?AW_ActorsSpawnVisitor(text,n):object_spawn(text,n,key);
        free(text);
    }
    if(!e)return 0;
    edict_refs_refresh();
    script=r.script;
    /* a levelled list's creature runs its own record's script (the list has none: MWSCRIPT-UNPLACED-ATTACH-62) */
    if(script==AWM_NONE && picked && !AW_MwvmLevelledScript(picked,&script))script=AWM_NONE;
    if(script!=AWM_NONE){
        int k;
        AW_MwvmDetach(key);       /* spawned again (a return, a load): its values parked, then on the new edict */
        k=attach_script(key,script,map_room?AWB_INTERIOR:0,NUM_FOR_EDICT(e),e->v.origin);
        if(k>=0)attach_edicts++;else attach_refused++;
    }
    placed_spawned++;
    return 1;
}
/* LOCAL dropped onto the ground under it (a short trace down; unchanged over nothing) */
static void place_ground(vec3_t local){
    vec3_t start,end;trace_t tr;
    VectorCopy(local,start);start[2]+=8;VectorCopy(local,end);end[2]-=256;
    tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,sv_player);
    if(!tr.startsolid && !tr.allsolid && tr.fraction<1)local[2]=tr.endpos[2];
}
/* SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77 (v0.0.77): a spot of its own for every actor placed in one place. OpenMW 0.51's
 * safePlaceObject (mwworld/worldimp.cpp 1318-1366) tests the way back to the reference against the world and doors
 * only (1347-1349: CollisionType_World | CollisionType_Door), never against actors, so every copy, spawn and summon
 * made from one standing place came onto the same spot: six dbg spawns stood inside one another, and a summon or a
 * PlaceAtPC stood inside the actor already there. OpenMW leaves such a pair overlapping and lets them walk apart
 * (mwphysics/actorconvexcallback.cpp: only a move toward the other's middle is stopped; movementsolver.cpp 52-53: the
 * stuck test leaves actor contacts out), which world.c AW_BodyOverlap does here; actors that stand still stayed one in
 * the other. Our own rule on top of it: a spot counts only where no body stands (spot_taken), the four directions in
 * OpenMW's order first, then a ring of spots around the reference (spot_stand); with no body there the spot is
 * OpenMW's own. The ring is ours, kept to the same rules: never through a wall or a door, never off a ledge. */
dfunction_t *ED_FindFunction (char *name);   /* pr_edict.c, as aw_actors.c declares it */
static int placeholder_edict(edict_t *e);    /* below: a dbg spawn model */
#define SPOT_GAP 2.0f          /* map units kept between a new person box and a body's box */
#define SPOT_RING_MIN 22.0f    /* the nearest ring: its eight spots, 45 degrees apart, a person box and a gap apart */
#define SPOT_RING_STEP 20.0f   /* map units (80 game units) from one ring to the next */
#define SPOT_RINGS 3
/* 1 when a person (world.qc aw_npc_floor: -7.32 -7.12 0 .. 7.32 7.12 33.25) standing at FEET would stand in a body:
 * the player, a resident or creature (SOLID_SLIDEBOX, its own box), one placed this tenth of a second that waits for its
 * first think (world.qc aw_npc: not solid, no box until aw_npc_floor gives both; THINK that function's number, -1
 * none; as aw_actors.c Stand finds it) or a dbg spawn model (no box): those two in the person box. One pass over the
 * edicts. */
static int spot_taken(const vec3_t feet,int think){
    int i;edict_t *e;vec3_t lo,hi;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free)continue;
        if(e->v.solid==SOLID_SLIDEBOX){VectorAdd(e->v.origin,e->v.mins,lo);VectorAdd(e->v.origin,e->v.maxs,hi);}
        else if((think>=0 && e->v.think==think && e->v.nextthink>0) || placeholder_edict(e)){
            lo[0]=e->v.origin[0]-AW_PERSON_HALF_X;lo[1]=e->v.origin[1]-AW_PERSON_HALF_Y;lo[2]=e->v.origin[2];
            hi[0]=e->v.origin[0]+AW_PERSON_HALF_X;hi[1]=e->v.origin[1]+AW_PERSON_HALF_Y;hi[2]=lo[2]+AW_PERSON_TOP;
        }else continue;
        if(feet[0]-AW_PERSON_HALF_X-SPOT_GAP<hi[0] && feet[0]+AW_PERSON_HALF_X+SPOT_GAP>lo[0] &&
           feet[1]-AW_PERSON_HALF_Y-SPOT_GAP<hi[1] && feet[1]+AW_PERSON_HALF_Y+SPOT_GAP>lo[1] &&
           feet[2]<hi[2] && feet[2]+AW_PERSON_TOP>lo[2])return 1;
    }
    return 0;
}
/* a ring spot SPOT, R map units out from BASE (the reference's feet), a person can stand on: OpenMW's ray from the spot
 * 30 game units up back to BACK (the reference 20 units up) meets no wall or door, and the person box, let down from
 * those 30 units up, has room there and lands on a walkable floor no lower than a step plus R under the feet (as far
 * as a walkable slope falls over R: a drop beyond it is a ledge); SPOT on that floor (as AW_NPCFloor sets an actor) */
static int spot_stand(const vec3_t base,const vec3_t back,float r,vec3_t spot){
    vec3_t mins,maxs,end;trace_t tr;
    spot[2]=base[2]+30*0.25f;
    tr=SV_Move(spot,vec3_origin,vec3_origin,(float *)back,MOVE_NOMONSTERS,sv_player);
    if(tr.fraction<1 || tr.startsolid)return 0;
    mins[0]=-AW_PERSON_HALF_X;mins[1]=-AW_PERSON_HALF_Y;mins[2]=0;
    maxs[0]=AW_PERSON_HALF_X;maxs[1]=AW_PERSON_HALF_Y;maxs[2]=AW_PERSON_TOP;
    VectorCopy(spot,end);end[2]=base[2]-AW_PATH_STEP-r;
    tr=SV_Move(spot,mins,maxs,end,MOVE_NOMONSTERS,sv_player);
    if(tr.startsolid || tr.allsolid || !(tr.fraction<1) || tr.plane.normal[2]<AW_WALKABLE_Z)return 0;
    VectorCopy(tr.endpos,spot);spot[2]+=0.25f;
    return 1;
}
/* OpenMW safePlaceObject: the spot DISTANCE (map units) in DIRECTION of BASE (the reference's feet) facing YAW; an actor
 * falls back to the next direction while the way from the spot to the reference is blocked, and (our rule, above) while
 * a body stands there; with all four blocked or taken the first free spot of the ring (SPOT_RINGS rings of eight,
 * the asked direction first, then 45 degrees to its right, to its left, and on round to straight opposite, as OpenMW
 * turns right before left), else the spot OpenMW takes, where the two walk apart (world.c AW_BodyOverlap). The eight
 * ways are sums of the facing's own vectors: no sine or cosine (the 68040 has no such FPU instruction, ENGINE-FPU-
 * UNIMPL-31). Cost: one pass over the edicts per spot tested, at most 4 + 24 spots, only when a spot is taken. */
static void place_spot(const vec3_t base,float yaw,float distance,int direction,int actor,vec3_t out){
    static const int order[4][4]={{0,3,2,1},{1,0,3,2},{2,1,0,3},{3,2,1,0}};
    static const float ring[8][2]={{1,0},{.70710678f,.70710678f},{.70710678f,-.70710678f},{0,1},{0,-1},
                                   {-.70710678f,.70710678f},{-.70710678f,-.70710678f},{-1,0}};
    vec3_t angles,forward,right,up,back,open,ahead,side,spot;int i,k,d,think=-1,opened=0;trace_t tr;float r;
    dfunction_t *first;
    angles[0]=angles[2]=0;angles[1]=yaw;AngleVectors(angles,forward,right,up);
    if(direction<0 || direction>3)direction=0;
    if(actor && (first=ED_FindFunction("aw_npc_floor"))!=NULL)think=(int)(first-pr_functions);
    VectorCopy(base,back);back[2]+=20*0.25f;
    for(i=0;i<4;i++){
        d=order[direction][i];
        for(k=0;k<3;k++){
            float v=d==0?forward[k]:d==1?-forward[k]:d==2?-right[k]:right[k];
            out[k]=base[k]+v*distance;
        }
        if(!actor)return;
        out[2]+=30*0.25f;                       /* 30 game units up for slopes, snapped down below */
        tr=SV_Move(out,vec3_origin,vec3_origin,back,MOVE_NOMONSTERS,sv_player);
        if(tr.fraction<1 || tr.startsolid)continue;   /* blocked: the next direction (every way blocked: the last) */
        place_ground(out);
        if(!spot_taken(out,think))return;             /* OpenMW's spot, no one standing there */
        if(!opened){VectorCopy(out,open);opened=1;}
    }
    for(k=0;k<3;k++){   /* the asked direction and its right hand */
        ahead[k]=direction==0?forward[k]:direction==1?-forward[k]:direction==2?-right[k]:right[k];
        side[k]=direction==0?right[k]:direction==1?-right[k]:direction==2?forward[k]:-forward[k];
    }
    for(i=0;i<SPOT_RINGS*8;i++){
        r=(distance>SPOT_RING_MIN?distance:SPOT_RING_MIN)+(float)(i/8)*SPOT_RING_STEP;
        for(k=0;k<2;k++)spot[k]=base[k]+(ring[i%8][0]*ahead[k]+ring[i%8][1]*side[k])*r;
        if(spot_stand(base,back,r,spot) && !spot_taken(spot,think)){VectorCopy(spot,out);return;}
    }
    if(opened){VectorCopy(open,out);}else place_ground(out);
}

/* --- summoned creatures (v0.0.62, SUMMONED-CREATURES-62; the rules of OpenMW 0.53 apps/openmw/mwmechanics/
 * summoning.cpp and actors.cpp, our own code). While a summoning effect (aw_effects.h AW_EffectSummon) is active on
 * the player, or on a person or creature in the loaded world (an NPC conjurer's own cast, aw_cast_rules.c; v0.0.74),
 * the creature its game setting names (maps/chim-summons.txt, tools/chim/actors.py summons_text) stands by its
 * summoner: it appears 120 game units in front of the caster (safePlaceObject, as PlaceAtPC and PlaceAtMe place,
 * summoning.cpp 122; since v0.0.77 never inside a body that stands there: place_spot),
 * follows it (AIFollow), comes back beside the player after a door or a load while the effect lasts, and goes when the
 * effect ends; when it dies its effect ends and its body goes a moment later. An NPC's summon goes too when its summoner
 * dies (its spells end with it) or is no longer in the loaded world. Its key is AW_ACTORS_SUMMONED | slot (aw_actors.h);
 * its entity is the actor table's base of the record. Appearing and going show Quake's teleport flash (the original's
 * summon start and end effects are not converted yet). It takes its summoner's foes by the original's rule (v0.0.74,
 * COMBAT-SUMMON-ALLY-62; aw_summon.h has the rules and their OpenMW places): the one its summoner struck or was struck
 * by (the hit attempt records, summon_hit_attempt) at once, one an NPC summoner fights once it sees and notices it,
 * never its summoner (summons_fight); the player's blows and harmful spells on it while it fights no one are friendly
 * hits until the fourth (summon_friendly_blow). Cost: a look over the 64 effect entries a frame while an effect is
 * active; a spawn reads one base from the actor table; the foes four times a second while a summon stands (the SUMMONS
 * slots, no edict scan); a reported hit attempt a look over the SUMMONS slots. */
#define SUMMONS 8                /* summoned creatures at once (the original has no limit; a spell has one or two) */
#define SUMMON_IDS 24            /* lines of maps/chim-summons.txt kept (the masters name 16, the expansions 6 more) */
#define SUMMON_DISTANCE (120*0.25f)   /* safePlaceObject's 120 game units, in map units */
#define SUMMON_BODY_SECONDS 3.0  /* a dead summoned creature's body stays this long (its death animation) */
#define SUMMON_FOE_SECONDS 0.25  /* how often the summons look for their summoners' foes */
typedef struct {
    unsigned char used,effect;
    unsigned char friendly,fought;   /* the player's friendly hits on it; it was in a fight at the last look */
    int entity;uint32_t key;double dead_at,retry_at;
    uint32_t owner;                  /* its summoner: AW_ACTOR_PLAYER_REF, or a person's or creature's reference */
    unsigned long hit;int hit_num;   /* an NPC summoner's hit attempt actor (0 none) and its edict */
} summon_t;
static summon_t summons[SUMMONS];
static struct {unsigned char effect;char id[32];} summon_ids[SUMMON_IDS];
static int summon_id_count=-1;   /* -1: the file not read yet */
static unsigned long summons_made,summons_ended,summons_died,summons_back,summons_no_creature;
/* v0.0.74: the player's hit attempt actor (kept whether a summon stands or not, as the original keeps it) and its edict;
 * the foes taken, the friendly hits, the NPCs' summons */
static unsigned long summon_player_hit;static int summon_player_hit_num;
static unsigned long summon_foes_at_once,summon_foes_on_sight,summon_friendly_hits,summon_friendly_turns,summons_npc;
static double summon_foe_clock;
static const char *summon_creature(int effect){
    int i;
    if(summon_id_count<0){
        static char text[1024];FILE *f=NULL;int n;char *p;
        summon_id_count=0;
        n=COM_FOpenFile("maps/chim-summons.txt",&f);
        if(!f)return NULL;
        if(n<=0 || n>=(int)sizeof(text) || fread(text,1,(size_t)n,f)!=(size_t)n)n=0;
        fclose(f);text[n]=0;
        for(p=text;*p && summon_id_count<SUMMON_IDS;){
            int number=0,k=0;
            while(*p>='0' && *p<='9' && number<1000){number=number*10+(*p-'0');p++;}
            if(*p==' ')p++;
            while(*p && *p!='\n' && *p!='\r'){if(k<31)summon_ids[summon_id_count].id[k++]=*p;p++;}
            summon_ids[summon_id_count].id[k]=0;
            if(k>0 && number<AW_EFFECT_COUNT && AW_EffectSummon(number))
                summon_ids[summon_id_count++].effect=(unsigned char)number;
            while(*p=='\n' || *p=='\r')p++;
        }
    }
    for(i=0;i<summon_id_count;i++)if(summon_ids[i].effect==effect)return summon_ids[i].id;
    return NULL;
}
static edict_t *summon_edict(const summon_t *s){
    edict_t *e;
    if(s->entity<=0 || s->entity>=sv.num_edicts)return NULL;
    e=EDICT_NUM(s->entity);
    return !e->free && ref_of_edict(e)==s->key?e:NULL;
}
static void summon_flash(const vec3_t at){
    MSG_WriteByte(&sv.datagram,svc_temp_entity);MSG_WriteByte(&sv.datagram,TE_TELEPORT);
    MSG_WriteCoord(&sv.datagram,at[0]);MSG_WriteCoord(&sv.datagram,at[1]);MSG_WriteCoord(&sv.datagram,at[2]);
}
/* DIVINE-ALMSIVI-INTERVENTION-74: once Divine or Almsivi Intervention has moved the player, OpenMW plays the
 * VFX_Summon_end look on him (spelleffects.cpp 486-497; Recall plays none); here the engine's own summon look
 * (summon_flash, as at a summon's end) at his place once he has arrived: the first frame in another scene, or after a
 * jump no walk makes in one frame, as soon as the client is in. Dropped unseen when he has not moved within
 * ARRIVAL_FLASH_SECONDS (a leave refused at the last moment); New Game drops it (AW_MwscriptNewGameReset). */
#define ARRIVAL_FLASH_SECONDS 60.0
#define ARRIVAL_FLASH_JUMP 512.0f
static char arrival_flash_scene[64];
static double arrival_flash_until;
static int arrival_flash_moved;
static vec3_t arrival_flash_last;
void AW_MwscriptArrivalFlash(void){
    if(!sv.active || !sv_player)return;
    Q_strcpy_bounded(arrival_flash_scene,sv.name,sizeof(arrival_flash_scene));
    VectorCopy(sv_player->v.origin,arrival_flash_last);
    arrival_flash_moved=0;arrival_flash_until=realtime+ARRIVAL_FLASH_SECONDS;
}
static void arrival_flash_tick(void){
    vec3_t d;
    VectorSubtract(sv_player->v.origin,arrival_flash_last,d);
    if(strcmp(sv.name,arrival_flash_scene) || DotProduct(d,d)>ARRIVAL_FLASH_JUMP*ARRIVAL_FLASH_JUMP)arrival_flash_moved=1;
    VectorCopy(sv_player->v.origin,arrival_flash_last);
    if(arrival_flash_moved && cls.signon==SIGNONS){
        arrival_flash_until=0;arrival_flash_moved=0;summon_flash(sv_player->v.origin);return;
    }
    if(!arrival_flash_moved && realtime>=arrival_flash_until)arrival_flash_until=0;
}
/* the creature of S's effect by the player now (a new summon, or one back after a door or a load); 1 spawned */
/* the summoner of S in the loaded world: the player, or the person's or creature's edict its effect landed on (the
 * effects' own edict list, fx_edict: no scan); NULL when it is not here */
static edict_t *summon_owner_edict(const summon_t *s){
    if(s->owner==AW_ACTOR_PLAYER_REF)return sv_player;
    return fx_edict(s->owner);
}
static int summon_spawn(summon_t *s){
    const char *id=summon_creature(s->effect);unsigned long n=0;char *text,*out,tail[40];vec3_t base,local;float yaw;
    edict_t *e,*o=summon_owner_edict(s);int t;
    s->entity=0;
    if(!id || !o || !(text=AW_ActorsBaseText(id,&n))){summons_no_creature++;return 0;}
    /* in front of the caster as it faces (the player's view, an actor's own facing: place_call's PlaceAtMe) */
    VectorCopy(o->v.origin,base);base[2]+=o->v.mins[2];yaw=o==sv_player?o->v.v_angle[1]:o->v.angles[1];
    place_spot(base,yaw,SUMMON_DISTANCE,0,1,local);
    t=sprintf(tail,"\n\"aw_ref\" \"%lu\"\n}",(unsigned long)s->key);
    out=n>=2 && text[n-1]=='}'?(char *)AW_TryMalloc(n+(unsigned long)t+1):NULL;
    if(out){memcpy(out,text,n-1);memcpy(out+n-1,tail,(size_t)t+1);}
    free(text);
    if(!out){summons_no_creature++;return 0;}
    e=AW_ActorsPlaceRow(s->key,local,yaw)?AW_ActorsSpawnVisitor(out,n-1+(unsigned long)t):NULL;
    free(out);
    if(!e){AW_ActorsPlacedForget(s->key);summons_no_creature++;return 0;}
    edict_refs_refresh();
    s->entity=NUM_FOR_EDICT(e);
    if(aw_mwscript_follow)aw_mwscript_follow(e,o,0,NULL);
    summon_flash(e->v.origin);
    /* the one line of a summon's arrival (a play check waits for it; a door or a load brings it back the same way) */
    Con_Printf("Summon: %s (effect %d, reference %lu) by %s.\n",id,s->effect,(unsigned long)s->key,
               o==sv_player?"you":o->v.netname?pr_strings+o->v.netname:"an actor");
    return 1;
}
static void summon_end(summon_t *s,int flash){
    edict_t *e=summon_edict(s);
    if(e){if(flash)summon_flash(e->v.origin);AW_ActorsRemove(e);edict_refs_refresh();}
    /* its row, its script's values (EXPANSION-SCRIPT-LIMITS-66) and its live record go with it: the slot's next summon
     * starts clean, never as the dead or hurt one before it (DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74) */
    key_forget(s->key);
    s->used=0;s->entity=0;
}
static void summons_tick(void){
    int i,k,used=0;aw_effect_info_t fx;
    if(!sv_player || !sv.active)return;
    for(i=0;i<SUMMONS;i++){
        summon_t *s=&summons[i];edict_t *e,*o;
        if(!s->used)continue;
        e=summon_edict(s);
        if(s->dead_at>0){if(realtime>=s->dead_at)summon_end(s,1);continue;}
        if(!AW_EffectsHasOn(s->owner,s->effect)){summon_end(s,1);summons_ended++;continue;}
        if(e && AW_ActorIsDead(e)){
            /* it died: its effect ends (OpenMW Actors: a dead summon's effect is removed), the body goes soon */
            AW_EffectsEnd(NULL,s->owner,s->effect);
            s->dead_at=realtime+SUMMON_BODY_SECONDS;summons_died++;continue;
        }
        /* an NPC's summon whose summoner left the loaded world (a door, a load): it goes, unseen; its effect stays on
         * the summoner and calls it up again when the summoner is back */
        if(s->owner!=AW_ACTOR_PLAYER_REF && (!(o=summon_owner_edict(s)) || o->free)){summon_end(s,0);continue;}
        if(!e && realtime>=s->retry_at){   /* gone with a door or a load: back by its summoner */
            if(summon_spawn(s))summons_back++;else s->retry_at=realtime+2;
        }
    }
    for(i=0;i<SUMMONS;i++)used+=summons[i].used;
    for(k=0;AW_EffectsNext(&k,&fx);){   /* each frame: one pass (MAGIC-ACTIVE-EFFECTS-CAP-32-75) */
        int free_slot=-1;edict_t *o=NULL;
        if(!AW_EffectSummon(fx.effect))continue;
        /* an NPC's own summoning effect (v0.0.74): its summoner alive in the loaded world, and two slots kept free for
         * the player's own summons */
        if(fx.owner!=AW_ACTOR_PLAYER_REF &&
           (used>=SUMMONS-2 || !(o=fx_edict(fx.owner)) || !is_actor(o) || AW_ActorIsDead(o)))continue;
        for(i=0;i<SUMMONS;i++){
            if(summons[i].used && summons[i].effect==fx.effect && summons[i].owner==fx.owner)break;
            if(!summons[i].used && free_slot<0)free_slot=i;
        }
        if(i<SUMMONS || free_slot<0)continue;
        memset(&summons[free_slot],0,sizeof(summon_t));
        summons[free_slot].used=1;summons[free_slot].effect=(unsigned char)fx.effect;
        summons[free_slot].owner=fx.owner;used++;
        summons[free_slot].key=AW_ACTORS_SUMMONED|(uint32_t)free_slot;
        if(summon_spawn(&summons[free_slot])){summons_made++;if(o)summons_npc++;}
        else summons[free_slot].retry_at=realtime+2;
    }
}
/* aw_combat.c aw_combat_hit_attempt (not in aw_combat.h, the CHIM world's key): ATTACKER's blow, shot or harmful spell
 * reached VICTIM, a hit or a miss (OpenMW 0.53 npc.cpp onHit 699-712, aw_summon.h AW_SummonHitNote): the player's record
 * keeps the first such one he struck or was struck by, an NPC summoner's (in its summons' slots) the same; a blow counts
 * when the attacker is the player or fights the victim. A look over the SUMMONS slots; no record but the player's while
 * no summon stands. */
extern void (*aw_combat_hit_attempt)(struct edict_s *attacker,struct edict_s *victim);
static unsigned long summon_ref_of(edict_t *e){
    return e==sv_player?(unsigned long)AW_ACTOR_PLAYER_REF:(unsigned long)ref_of_edict(e);
}
static void summon_hit_attempt(edict_t *attacker,edict_t *victim){
    unsigned long a,v;int counts,pl=0,i;edict_t *t=NULL;
    if(!attacker || !victim || attacker==victim || attacker->free || victim->free || !sv_player)return;
    if(!(a=summon_ref_of(attacker)) || !(v=summon_ref_of(victim)))return;
    if(attacker!=sv_player)t=AW_CombatTargetOf(attacker,&pl);
    counts=attacker==sv_player || (victim==sv_player?pl:t==victim);
    if(victim==sv_player && AW_SummonHitNote(&summon_player_hit,a,counts))summon_player_hit_num=NUM_FOR_EDICT(attacker);
    if(attacker==sv_player && AW_SummonHitNote(&summon_player_hit,v,counts))summon_player_hit_num=NUM_FOR_EDICT(victim);
    for(i=0;i<SUMMONS;i++){
        summon_t *s=&summons[i];
        if(!s->used || s->owner==AW_ACTOR_PLAYER_REF)continue;
        if(s->owner==v && AW_SummonHitNote(&s->hit,a,counts))s->hit_num=NUM_FOR_EDICT(attacker);
        else if(s->owner==a && AW_SummonHitNote(&s->hit,v,counts))s->hit_num=NUM_FOR_EDICT(victim);
    }
}
/* the edict a hit attempt record names (NUM, its edict when noted; REF its reference): NULL when it is gone */
static edict_t *summon_named(int num,unsigned long ref){
    edict_t *x;
    if(ref==AW_ACTOR_PLAYER_REF)return sv_player;
    if(!ref || num<=0 || num>=sv.num_edicts)return NULL;
    x=EDICT_NUM(num);
    return !x->free && ref_of_edict(x)==ref?x:NULL;
}
/* actors.cpp 1553-1589: does the record OWNER (the player when sv_player) keeps on X stay (AW_SummonHitKept) */
static int summon_hit_stays(edict_t *owner,edict_t *x){
    float range=7168*AW_MOVE_UNIT_SCALE;vec3_t d;int other_fights,owner_fights,pl=0;const aw_fighter_t *f;
    if(!owner || !x)return 0;
    other_fights=x==sv_player || ((f=AW_CombatFighter(x))!=NULL && !f->dead);
    owner_fights=owner==sv_player || ((f=AW_CombatFighter(owner))!=NULL && !f->dead &&
                                      (AW_CombatTargetOf(owner,&pl)!=NULL || pl));
    VectorSubtract(x->v.origin,sv_player->v.origin,d);
    {int other_in=DotProduct(d,d)<=range*range,owner_in;
     VectorSubtract(owner->v.origin,sv_player->v.origin,d);owner_in=DotProduct(d,d)<=range*range;
     return AW_SummonHitKept(owner==sv_player,!AW_ActorIsDead(owner),owner_fights,   /* the player's own store too */
                             owner_in,1,!AW_ActorIsDead(x),other_fights,other_in);}
}
/* the summon E joins the fight against X (the player, or an actor: one in no fight yet is engaged with its own sheet);
 * 1 when it fights X (join_against's way, with the cause the console's engage line names) */
static int fight_sheet(edict_t *e,aw_fighter_t *out);   /* below, with the allies' joins */
static int detected(edict_t *observer,edict_t *actor);   /* below, with the crimes' witnesses */
static int summon_join(edict_t *e,edict_t *x,const char *why){
    aw_fighter_t sheet,other;aw_actor_t *a=record_of_edict(e);int ok=0;const aw_fighter_t *b=NULL;
    if(!fight_sheet(e,&sheet))return 0;
    if(x!=sv_player && !AW_CombatFighter(x)){if(!fight_sheet(x,&other))return 0;b=&other;}
    AW_CombatEngageCause(why);
    if(x==sv_player){if((ok=AW_CombatEngage(e,&sheet,NULL))!=0)order_set(a,AW_ACTOR_PLAYER_REF);}
    else if((ok=AW_CombatEngageAgainst(e,&sheet,x,b))!=0)order_set(a,ref_of_edict(x));
    AW_CombatEngageCause(NULL);
    return ok;
}
/* the summons take their summoners' foes (aw_summon.h AW_SummonFoe; OpenMW 0.53 actors.cpp engageCombat 618-803), four
 * times a second: the records first kept or dropped (actors.cpp 1553-1589), then each summon standing alive and in no
 * fight takes its summoner's hit attempt actor at once, or the one an NPC summoner fights once it sees and notices it */
static void summons_fight(double dt){
    int i,mod[2];
    summon_foe_clock+=dt;if(summon_foe_clock<SUMMON_FOE_SECONDS)return;summon_foe_clock=0;
    if(!sv_player || !sv.active || !AW_MwscriptActors())return;
    if(summon_player_hit && !summon_hit_stays(sv_player,summon_named(summon_player_hit_num,summon_player_hit)))
        summon_player_hit=0,summon_player_hit_num=0;
    for(i=0;i<SUMMONS;i++){
        summon_t *s=&summons[i];edict_t *e,*o,*x=NULL;aw_summon_view_t v;unsigned long foe;int how,pl=0;
        const aw_fighter_t *f;
        if(!s->used || s->dead_at>0 || !(e=summon_edict(s)))continue;
        o=summon_owner_edict(s);
        if(s->hit && (!o || !summon_hit_stays(o,summon_named(s->hit_num,s->hit))))s->hit=0,s->hit_num=0;
        memset(&v,0,sizeof(v));
        v.summon=s->key;v.summoner=s->owner;
        v.summon_alive=!AW_ActorIsDead(e);
        v.summoner_alive=o && !o->free && !AW_ActorIsDead(o);
        v.calm=(ai_effects_edict(e,mod)&AW_AI_FX_CALM)!=0;
        if((f=AW_CombatFighter(e))!=NULL && !f->dead){
            edict_t *t=AW_CombatTargetOf(e,&pl);
            v.fights=pl?(unsigned long)AW_ACTOR_PLAYER_REF:t?summon_ref_of(t):1;   /* 1: a fight with no target yet */
        }
        /* its friendly hits go back to 0 once its fight has ended (aisequence.cpp 86-89, 258-262) */
        if(!v.fights && s->fought)s->friendly=0;
        s->fought=v.fights!=0;
        if(s->owner==AW_ACTOR_PLAYER_REF)v.hit=summon_player_hit;
        else{
            edict_t *t;
            v.hit=s->hit;
            if(o && (t=AW_CombatTargetOf(o,&pl))!=NULL)v.target=summon_ref_of(t);
            else if(o && pl)v.target=AW_ACTOR_PLAYER_REF;
        }
        how=AW_SummonFoe(&v,&foe);
        if(how==AW_SUMMON_STAY)continue;
        if(foe==AW_ACTOR_PLAYER_REF)x=sv_player;
        else if(how==AW_SUMMON_AT_ONCE)x=summon_named(s->owner==AW_ACTOR_PLAYER_REF?summon_player_hit_num:s->hit_num,foe);
        else if(o)x=AW_CombatTargetOf(o,&pl);
        if(!x || x==e || x==o)continue;
        if(x!=sv_player && AW_ActorIsDead(x))continue;
        /* one the summoner fights: once it sees and notices it (getLOS and the awareness check, actors.cpp 798) */
        if(how==AW_SUMMON_ON_SIGHT && (!AW_CrimeSight(e,x) || !detected(e,x)))continue;
        if(!summon_join(e,x,how==AW_SUMMON_AT_ONCE?"a summoned creature takes its summoner's attacker or target":
                                                  "a summoned creature takes the one its summoner fights"))continue;
        if(how==AW_SUMMON_AT_ONCE)summon_foes_at_once++;else summon_foes_on_sight++;
        if(Cvar_VariableValue("aw_combat_readout"))
            Con_Printf("Summon: %s takes %s as its foe (%s)\n",e->v.netname?pr_strings+e->v.netname:"a summoned creature",
                       x==sv_player?"you":x->v.netname?pr_strings+x->v.netname:"an actor",
                       how==AW_SUMMON_AT_ONCE?"its summoner's hit attempt, at once":"its summoner fights it, on sight");
    }
}
/* aw_combat.c aw_combat_friendly_blow (not in aw_combat.h): the player's melee blow or harmful spell on VICTIM, an actor in
 * no fight: when it is one of his own summons, a friendly hit (OpenMW 0.53 combat.cpp friendlyHit 783-804,
 * AW_SummonFriendlyHit): 1 (no fight, no assault) until the fourth; REACHED 0, a swing that did not reach it: 1, not
 * counted (no onHit). One of his own followers or escorts: the same, by its own count (follower_friendly_blow). 0 for
 * anyone else, and at the fourth: the blow is an attack as on anyone */
extern int (*aw_combat_friendly_blow)(struct edict_s *victim,int reached);
/* GUARDS-FIGHT-EACH-OTHER-65: the player's friendly hits on his own followers and escorts (OpenMW 0.53 combat.cpp
 * friendlyHit 783-804: anyone who sides with the player, 789-792, actors.cpp 2175; a guard's pursuit to arrest is no
 * side, aipackage.hpp 41, and aw_ambient.c AW_AmbientLeaderOf gives NULL for it). Called, as for the summons, from
 * aw_combat.c for a victim in no fight (npc.cpp onHit 688: only one not in a fight with the player), a melee blow
 * (player_strike) or a harmful spell (AW_CombatSpellHit), never a shot (npc.cpp 692: no friendly fire at range).
 * Each follower's count is its own (aw_summon.h AW_SummonFollowerHit), looked at once a second (follower_hits_look,
 * from join_fights: back to 0 once its fight has ended, aisequence.cpp 86-89, 258-262) and emptied at a load and New
 * Game (actors_import; creaturestats.cpp 524: not saved). Before v0.0.76 the first blow on a follower was an assault
 * and started its fight with the player. Not yet: the Hit line it says at a friendly hit (combat.cpp 801-802: the Hit
 * topic with FriendHit 1 to 3), whose lines the voice table leaves out (src/mwad/npc.py STATIC_CONDITIONS, FriendHit
 * 0); the blow's damage, which a friendly hit still does in the original (here the blow meets no one, as on a summon) */
static aw_summon_follower_t follower_hits[AW_SUMMON_FOLLOWERS_KEPT];
static unsigned long follower_friendly_hits,follower_friendly_turns;
static int follower_friendly_blow(edict_t *victim,int reached){
    int friendly,count=0;uint32_t ref;
    if(!sv_player || AW_AmbientLeaderOf(victim)!=sv_player || !(ref=ref_of_edict(victim)))return 0;
    if(!reached)return 1;     /* a swing that did not reach it: no onHit, nothing counted (as on a summon) */
    friendly=AW_SummonFollowerHit(follower_hits,AW_SUMMON_FOLLOWERS_KEPT,ref,NUM_FOR_EDICT(victim),0,&count);
    if(friendly)follower_friendly_hits++;else follower_friendly_turns++;
    if(Cvar_VariableValue("aw_combat_readout"))
        Con_Printf(friendly?"Follower: your hit on %s, who follows you, is a friendly hit (%d of %d)\n":
                   "Follower: your hit on %s, who follows you, is an attack (friendly hit %d of %d): it fights you\n",
                   victim->v.netname?pr_strings+victim->v.netname:"a follower",count,AW_SUMMON_FRIENDLY_HITS-1);
    return friendly;
}
/* once a second (join_fights): each kept follower's count as its fights are now; one not on this map stays as it is */
static void follower_hits_look(void){
    int i;
    for(i=0;i<AW_SUMMON_FOLLOWERS_KEPT;i++){
        aw_summon_follower_t *k=&follower_hits[i];edict_t *e;const aw_fighter_t *f;
        if(!k->ref || k->num<=0 || k->num>=sv.num_edicts)continue;
        e=EDICT_NUM(k->num);
        if(e->free || ref_of_edict(e)!=(uint32_t)k->ref)continue;
        f=AW_CombatFighter(e);
        AW_SummonFollowerLook(k,f && !f->dead);
    }
}
static int summon_friendly_blow(edict_t *victim,int reached){
    int i,friendly;uint32_t ref;
    if(!victim || victim->free || !(ref=ref_of_edict(victim)))return 0;
    for(i=0;i<SUMMONS;i++){
        summon_t *s=&summons[i];
        if(!s->used || s->key!=ref || s->owner!=AW_ACTOR_PLAYER_REF || s->dead_at>0)continue;
        if(!reached)return 1;
        friendly=AW_SummonFriendlyHit(0,&s->friendly);
        if(friendly)summon_friendly_hits++;else summon_friendly_turns++;
        if(Cvar_VariableValue("aw_combat_readout"))
            Con_Printf(friendly?"Summon: your blow on %s, your own summon, is a friendly hit (%d of %d)\n":
                       "Summon: your blow on %s, your own summon, is an attack (friendly hit %d of %d): it fights you\n",
                       victim->v.netname?pr_strings+victim->v.netname:"a summoned creature",(int)s->friendly,
                       AW_SUMMON_FRIENDLY_HITS-1);
        return friendly;
    }
    return follower_friendly_blow(victim,reached);   /* GUARDS-FIGHT-EACH-OTHER-65: his followers and escorts */
}
/* one copy of row R (number ROW) at LOCAL on this map facing YAW: 1 made; an actor's new reference in placed_last */
static uint32_t placed_last;
static int place_here(int row,const place_row_t *r,const vec3_t local,float yaw){
    if(r->kind==PLACE_ITEM){
        int at;int32_t where;float game[3];char id[64];
        if(!read_string(r->id,id,sizeof(id)) || !AW_PlacedWhere(local,&at,&where,game))return 0;
        return AW_InventoryPlace(id,at,where,game,yaw);
    }
    {uint32_t key=placed_key(row);
     if(!key || !AW_ActorsPlaceRow(key,local,yaw))return 0;
     if(!placed_spawn(key)){AW_ActorsPlacedForget(key);AW_MwvmForget(key);return 0;}
     placed_last=key;
     return 1;}
}
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: a script's PlaceAtPC or PlaceAtMe (FUNCTION) of row R that made something, told to
 * the rest's end line while a rest runs or its line is due (aw_rest.h AW_RestPlaced) and to dbg events attack */
static void placed_tell(int instance,const place_row_t *r,int function){
    char who[96],id[48],what[96];const char *verb=function==AWF_PLACEATPC?"PlaceAtPC":"PlaceAtMe";
    script_who(instance,who,sizeof(who));
    if(!read_string(r->id,id,sizeof(id)))strcpy(id,"?");
    if(r->kind==PLACE_ACTOR && placed_last)snprintf(what,sizeof(what),"%s (reference %lu)",id,(unsigned long)placed_last);
    else snprintf(what,sizeof(what),"%s",id);
    if(AW_RestWatching())AW_RestPlaced(what,who,verb);
    if(aw_event_placed && r->kind==PLACE_ACTOR && placed_last)aw_event_placed(placed_last,id,who,verb);
}
/* --- dbg spawn (DBG-SPAWN-MENU-67): any NPC or creature the build has a model for (the actor table's base of the record,
 * aw_actors.h AW_ActorsBaseText), in front of the player as a summon appears (safePlaceObject: 120 game units ahead, the
 * next direction when that way is blocked, on the ground; since v0.0.77 also the next where a body stands, then a ring
 * of spots around the player: place_spot), facing the player, a new reference AW_ACTORS_SPAWNED | slot.
 * FULL 1 (the box's "[x] spawn in with base attributes", the default): the actor as the game makes one, its record's
 * stats, behaviour (its Fight rating: an aggressive one attacks), carried items, and its record's script: the levelled
 * lists' row of the record (LACT) or the script of a placed reference of the same id (BNAM, then that reference's BIND
 * row). FULL 0: its model only, standing, with no behaviour, script or fight (a placeholder to look at). A spawned one
 * stays while its place is loaded; leaving or a load does not bring it back (the next spawn in its slot forgets
 * everything kept under the old key, key_forget: a new reference each time). Cost: one base read from the actor table
 * and a few binary-search reads, and the key's forget; nothing per frame. */
#define SPAWN_DISTANCE (120*0.25f)
/* GYM-SPAWN-ANY-ACTOR-73 (aw_gym.c sets it while a gym visit lasts; NULL elsewhere: one pointer test a spawn): told of
 * every dbg spawn (the record ID, its KEY, its entity E, FULL); 0 keeps the record's script off. In the stats gym a
 * spawned one is the record's stats, behaviour and items without its script: a script would act on the quests, the
 * globals and the journal the player takes back from the gym (docs/STATS_GYM.md "Spawning"). */
int (*aw_spawn_seen)(const char *id,uint32_t key,edict_t *e,int full);
static unsigned long spawns_made,spawns_refused,spawns_removed;
static int spawn_cursor;
static string_t placeholder_class;static void *placeholder_map;
static int spawned_key(uint32_t key){return key>=AW_ACTORS_SPAWNED && key<AW_ACTORS_SPAWNED+AW_ACTORS_SPAWNED_SLOTS;}
static int placeholder_edict(edict_t *e){
    return e && !e->free && placeholder_map==(void *)sv.worldmodel && placeholder_class && e->v.classname==placeholder_class;
}
/* a free slot: one whose actor is not here, its key forgotten whole (key_forget: its old row, script values, live record
 * with its health, effects and the rest; DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74), so the one spawned in it is a new
 * reference; -1 all 256 are here */
static int spawn_slot(void){
    int n,slot;uint32_t key;
    for(n=0;n<(int)AW_ACTORS_SPAWNED_SLOTS;n++){
        slot=(spawn_cursor+n)%(int)AW_ACTORS_SPAWNED_SLOTS;key=AW_ACTORS_SPAWNED|(uint32_t)slot;
        if(edict_of_ref(key))continue;
        key_forget(key);
        spawn_cursor=slot+1;
        return slot;
    }
    return -1;
}
/* the script a placed reference of the record whose folded id hashes to H runs (BNAM by the id's hash, then the BIND row
 * of its first reference); 1 found */
static int bound_script(uint32_t h,int *script){
    uint32_t off,rows,bytes,lo=0,hi,ref;unsigned char b[8];FILE *f=NULL;long base,low=0,high;unsigned char row[24];int found=0;
    if(!AW_MwvmSection("BNAM",&off,&rows,&bytes) || !rows)return 0;
    hi=rows;
    while(lo<hi){
        uint32_t mid=(lo+hi)/2,v;
        if(actor_read(NULL,off+8u*mid,b,4))return 0;
        v=((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|b[3];
        if(v<h)lo=mid+1;else hi=mid;
    }
    if(lo>=rows || actor_read(NULL,off+8u*lo,b,8) || (((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|b[3])!=h)
        return 0;
    ref=((uint32_t)b[4]<<24)|((uint32_t)b[5]<<16)|((uint32_t)b[6]<<8)|b[7];
    if(!AW_MwvmSection("BIND",&off,&rows,&bytes) || !rows || COM_FOpenFile(FILE_NAME,&f)<=0 || !f){if(f)fclose(f);return 0;}
    base=ftell(f);high=(long)rows-1;
    while(low<=high){
        long mid=(low+high)/2;uint32_t r;
        if(fseek(f,base+(long)off+24L*mid,SEEK_SET) || fread(row,1,24,f)!=24)break;
        r=((uint32_t)row[0]<<24)|((uint32_t)row[1]<<16)|((uint32_t)row[2]<<8)|row[3];
        if(r<ref)low=mid+1;else if(r>ref)high=mid-1;
        else{*script=(row[4]<<8)|row[5];found=1;break;}
    }
    fclose(f);
    return found;
}
/* DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74: the refusal of a record the actor table has no base for says where the id
 * table puts it (aw_dbgspawn.h AW_SpawnMissWords): one open of tp-ids.lut, its binary search and a row read a placement
 * (up to 64), only on a refused dbg spawn */
static void spawn_miss(const char *id){
    FILE *f=NULL;long size,miss_places=0,miss_rooms=0;int kind=0,found=-1;char map[AW_TP_MAP],line[400];
    map[0]=0;
    size=COM_FOpenFile((char *)"tp-ids.lut",&f);
    if(size>=AW_TPI_HEADER && f)found=AW_TpIdsWhere(f,ftell(f),size,id,&kind,&miss_places,&miss_rooms,map);
    if(f)fclose(f);
    AW_SpawnMissWords(id,found,kind,miss_places,miss_rooms,map,line,sizeof(line));
    Con_Printf("%s",line);
}
int AW_MwscriptSpawn(const char *id,int full){
    unsigned long n=0;char *text,*out,tail[40],folded[64];vec3_t base,local;float yaw;edict_t *e;int t,i,slot,script=-1;
    uint32_t key;const char *how="";int script_off;
    if(!sv.active || !sv_player || !id || !*id){Con_Printf("dbg spawn: start the game first.\n");return 0;}
    if(!(text=AW_ActorsBaseText(id,&n))){
        spawn_miss(id);
        spawns_refused++;return 0;
    }
    if((slot=spawn_slot())<0){
        free(text);Con_Printf("dbg spawn: %ld spawned ones are here already; dbg despawn all first.\n",(long)AW_ACTORS_SPAWNED_SLOTS);
        spawns_refused++;return 0;
    }
    key=AW_ACTORS_SPAWNED|(uint32_t)slot;
    VectorCopy(sv_player->v.origin,base);base[2]+=sv_player->v.mins[2];yaw=sv_player->v.v_angle[1];
    place_spot(base,yaw,SPAWN_DISTANCE,0,1,local);
    t=sprintf(tail,"\n\"aw_ref\" \"%lu\"\n}",(unsigned long)key);
    out=n>=2 && text[n-1]=='}'?(char *)AW_TryMalloc(n+(unsigned long)t+1):NULL;
    if(out){memcpy(out,text,n-1);memcpy(out+n-1,tail,(size_t)t+1);}
    free(text);
    e=out && AW_ActorsPlaceRow(key,local,yaw+180)?AW_ActorsSpawnVisitor(out,n-1+(unsigned long)t):NULL;
    free(out);
    if(!e){
        AW_ActorsPlacedForget(key);spawns_refused++;
        Con_Printf("dbg spawn: %s could not be spawned here (dbg creatures off, no free entity, or its record is dead).\n",id);
        return 0;
    }
    edict_refs_refresh();
    /* GYM-SPAWN-ANY-ACTOR-73: the stats gym is told before the script attaches; in the gym the script stays off */
    script_off=aw_spawn_seen && !aw_spawn_seen(id,key,e,full);
    if(full && script_off)how=", its script off (the stats gym)";
    else if(full){
        for(i=0;id[i] && i<(int)sizeof(folded)-1;i++)folded[i]=(char)tolower((unsigned char)id[i]);
        folded[i]=0;
        if(AW_MwvmLevelledScript(AW_MwvmTextHash(folded,i),&script) || bound_script(AW_MwvmTextHash(folded,i),&script)){
            if(attach_script(key,script,map_room?AWB_INTERIOR:0,NUM_FOR_EDICT(e),e->v.origin)>=0){attach_edicts++;how=", its script runs";}
            else{attach_refused++;how=", its script could not attach";}
        }
    }else{
        /* the model only: out of every actor system (behaviour, fights, dialogue, the area's actor window) */
        if(placeholder_map!=(void *)sv.worldmodel || !placeholder_class){
            placeholder_class=ED_NewString("aw_dbg_placeholder")-pr_strings;placeholder_map=(void *)sv.worldmodel;
        }
        AW_CombatForget(e);
        e->v.classname=placeholder_class;e->v.think=0;e->v.nextthink=0;e->v.movetype=MOVETYPE_NONE;
        e->v.takedamage=DAMAGE_NO;VectorCopy(vec3_origin,e->v.velocity);
        AW_ActorsPlacedForget(key);
        SV_LinkEdict(e,false);
        how=", its model only";
    }
    summon_flash(e->v.origin);
    spawns_made++;
    AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark: dbg spawn placed one */
    Con_Printf("dbg spawn: %s (%s, ref %lu)%s.\n",e->v.netname?pr_strings+e->v.netname:id,id,(unsigned long)key,how);
    return 1;
}
/* --- the creature of a wilderness rest that is cut short (v0.0.67, REST-CUT-NO-CREATURE-67; the rules of OpenMW 0.51
 * mwgui/waitdialog.cpp onWaitingInterrupted and mwworld/worldimp.cpp spawnRandomCreature, our own code): when the rest
 * stops (aw_wait.c, its interruption hour) the region's sleep list (levelup/rest.txt "sleepregion", the region record's
 * BNAM) gives 1 + a roll below iNumberCreatures creatures (1 in the game data, so one), each a pick of the list at the
 * player's level (aw_actors.c AW_ActorsLevelledText; the builder puts every region's sleep list in the actor table:
 * tools/chim/actors.py named_lists), placed 220 units in front of the player, the next direction when that way is
 * blocked or a body stands there, on the ground (safePlaceObject, as a summon appears; place_spot), facing the
 * player, as the game makes it: its record's
 * stats, behaviour (a hostile one attacks) and script. Its key is a dbg spawn slot (AW_ACTORS_SPAWNED | slot): it stays
 * while its place is loaded; leaving or a load does not bring it back (the original keeps it in the cell). Cost: one
 * base and one list roll read from the actor table, at the end of a rest; nothing per frame. */
#define REST_CREATURE_DISTANCE (220*0.25f)
static unsigned long rest_creatures,rest_creatures_none;
static void rest_creature(const char *sleep_list){
    unsigned long n=0;char *text,*out,tail[40];vec3_t base,local;float yaw;edict_t *e;int t,slot,script=-1;
    unsigned hash=0;uint32_t key;
    if(!sv.active || !sv_player || !sleep_list || !*sleep_list || (slot=spawn_slot())<0){rest_creatures_none++;return;}
    key=AW_ACTORS_SPAWNED|(uint32_t)slot;
    if(!(text=AW_ActorsLevelledText(sleep_list,key,&n,&hash))){
        AW_ActorsPlacedForget(key);rest_creatures_none++;
        Con_Printf("rest: the sleep list %s gave no creature this build can make (none at this level, or no model).\n",
                   sleep_list);
        return;
    }
    VectorCopy(sv_player->v.origin,base);base[2]+=sv_player->v.mins[2];yaw=sv_player->v.v_angle[1];
    place_spot(base,yaw,REST_CREATURE_DISTANCE,0,1,local);
    t=sprintf(tail,"\n\"aw_ref\" \"%lu\"\n}",(unsigned long)key);
    out=n>=2 && text[n-1]=='}'?(char *)AW_TryMalloc(n+(unsigned long)t+1):NULL;
    if(out){memcpy(out,text,n-1);memcpy(out+n-1,tail,(size_t)t+1);}
    free(text);
    e=out && AW_ActorsPlaceRow(key,local,yaw+180)?AW_ActorsSpawnVisitor(out,n-1+(unsigned long)t):NULL;
    free(out);
    if(!e){AW_ActorsPlacedForget(key);rest_creatures_none++;
        Con_Printf("rest: the creature of %s could not be placed here (no free entity).\n",sleep_list);return;}
    edict_refs_refresh();
    if(hash && AW_MwvmLevelledScript(hash,&script) &&
       attach_script(key,script,map_room?AWB_INTERIOR:0,NUM_FOR_EDICT(e),e->v.origin)>=0)attach_edicts++;
    rest_creatures++;spawns_made++;
    Con_Printf("rest: interrupted by %s from %s (ref %lu).\n",e->v.netname?pr_strings+e->v.netname:"a creature",sleep_list,
               (unsigned long)key);
    {   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the creature on the rest's end line, and its placer for dbg events attack */
        eval_t *v=field_source(e);char id[48],what[96],list[80];
        snprintf(id,sizeof(id),"%s",v && v->string?pr_strings+v->string:"?");
        snprintf(what,sizeof(what),"%s (reference %lu)",id,(unsigned long)key);AW_RestPlaced(what,NULL,NULL);
        if(aw_event_placed){snprintf(list,sizeof(list),"sleep list %s",sleep_list);
                            aw_event_placed(key,id,list,"the rest's wilderness roll");}
    }
}
/* dbg despawn's click (aw_companion.c): the aimed actor goes; a spawned one with everything kept under its key
 * (key_forget), a game actor until its place loads again (its row of the world change list stays as it was) */
static void spawn_remove(edict_t *e){
    eval_t *v;uint32_t key;
    if(!e || e->free)return;
    v=field_ref(e);key=v && v->_float>0?(uint32_t)v->_float:0;
    Con_Printf("dbg despawn: %s%s\n",e->v.netname?pr_strings+e->v.netname:"?",
               spawned_key(key)?" (spawned) is gone":" is gone until its place loads again");
    summon_flash(e->v.origin);
    if(key && !spawned_key(key))AW_MwvmDetach(key);   /* its script's values parked, as an actor leaving the map */
    if(placeholder_edict(e))ED_Free(e);else AW_ActorsRemove(e);
    if(spawned_key(key))key_forget(key);   /* after its fight's sheet went onto its record (AW_ActorsRemove) */
    edict_refs_refresh();
    spawns_removed++;
}
void AW_MwscriptDespawnAll(void){
    int i,n=0;edict_t *e;eval_t *v;uint32_t key;
    if(!sv.active){Con_Printf("dbg despawn all: start the game first.\n");return;}
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || !(v=field_ref(e)) || !spawned_key(key=v->_float>0?(uint32_t)v->_float:0))continue;
        if(placeholder_edict(e))ED_Free(e);else AW_ActorsRemove(e);
        key_forget(key);   /* the key read before the edict went */
        n++;spawns_removed++;
    }
    if(n)edict_refs_refresh();
    Con_Printf("dbg despawn all: %d spawned one%s gone (spawned %lu, refused %lu, removed %lu this session).\n",n,n==1?"":"s",
               spawns_made,spawns_refused,spawns_removed);
}
static int place_call(int instance,int target,int function,const aw_mwcell_t *numbers,int count){
    place_row_t r;vec3_t base,local;float yaw=0;int i,row,copies=1,made=0;
    if(function==AWF_PLACEATPC || function==AWF_PLACEATME){
        edict_t *e=NULL;int n;
        if(count<4)return 0;                   /* not the compiler's carried form: stays "not yet" */
        row=numbers[3].i;copies=numbers[0].i;
        if(!place_row(row,&r)){places_refused++;return 1;}
        if(copies<1)return 1;                  /* OpenMW: none (a negative count is its script error) */
        if(copies>PLACE_COPIES)copies=PLACE_COPIES;
        if(function==AWF_PLACEATPC){
            if(!sv_player){places_refused++;return 1;}
            e=sv_player;VectorCopy(e->v.origin,base);base[2]+=e->v.mins[2];yaw=e->v.v_angle[1];
        }else{
            if((n=locate(instance,target,base))<0){places_refused++;return 1;}
            if(n>0 && (e=edict_of(n))!=NULL && !e->free){
                if(e->v.solid!=SOLID_BSP)base[2]+=e->v.mins[2];
                yaw=e==sv_player?e->v.v_angle[1]:e->v.angles[1];
            }
        }
        placed_last=0;
        for(i=0;i<copies;i++){   /* each copy its own spot, as OpenMW's loop (transformationextensions.cpp 614-623) */
            place_spot(base,yaw,numbers[1].f*0.25f,numbers[2].i,r.kind==PLACE_ACTOR,local);
            made+=place_here(row,&r,local,yaw);
        }
        if(made && (aw_event_placed || AW_RestWatching()))placed_tell(instance,&r,function);   /* the rest's line, dbg events */
    }else if(function==AWF_PLACEITEM){
        float game[3];
        if(count<5)return 0;
        row=numbers[4].i;
        if(!place_row(row,&r)){places_refused++;return 1;}
        for(i=0;i<3;i++)game[i]=numbers[i].f;
        yaw=-numbers[3].f;                     /* the original's degrees clockwise; Quake's yaw turns the other way */
        if(!AW_SourceToWorld(sv.name,game,local))for(i=0;i<3;i++)local[i]=game[i]/4.0f+room_shift[i];
        if(r.kind==PLACE_ACTOR)place_ground(local);
        made=place_here(row,&r,local,yaw);
    }else{                                     /* AWF_PLACEITEMCELL */
        float pos[3];int kind,here;long where;
        if(count<7)return 0;
        row=numbers[6].i;
        if(!place_row(row,&r)){places_refused++;return 1;}
        for(i=0;i<3;i++)pos[i]=numbers[i].f;
        yaw=numbers[3].f;kind=numbers[4].i;where=numbers[5].i;
        if(kind==AWM_MOVE_ROOM){
            here=map_room && where==map_room;
            /* an actor: the room map's units; an item: room-local game units */
            for(i=0;i<3;i++)local[i]=r.kind!=PLACE_ITEM?pos[i]:pos[i]/4.0f+room_shift[i];   /* an object as an actor */
        }else here=!map_room && AW_SourceToWorld(sv.name,pos,local);
        if(here){
            if(r.kind==PLACE_ACTOR)place_ground(local);
            made=place_here(row,&r,local,yaw);
        }else if(r.kind==PLACE_ITEM){
            /* the row lies in that place until it loads (a room: its number; outdoors: the exterior cell) */
            char id[64];int32_t w=kind==AWM_MOVE_ROOM?(int32_t)where:
                (int32_t)(((uint32_t)(int16_t)floor(pos[0]/8192.0f)<<16)|((uint32_t)(int)floor(pos[1]/8192.0f)&0xffffU));
            made=read_string(r.id,id,sizeof(id)) && aw_ledger_on &&
                 AW_LedgerPlaceItem(&aw_state,&aw_ledger,id,1,kind==AWM_MOVE_ROOM?AW_AT_ROOM:AW_AT_CELL,w,pos,yaw)!=0;
            if(made)places_away++;
        }else{
            /* an actor's row puts it there (a room: its map units; outdoors the island's: game units / 4) */
            uint32_t key=placed_key(row);float island[3];
            for(i=0;i<3;i++)island[i]=pos[i]*0.25f;
            made=key && AW_ActorsMoveTo(key,kind==AWM_MOVE_ROOM?where:0,kind==AWM_MOVE_ROOM?pos:island,yaw);
            if(made)places_away++;
        }
        copies=1;
    }
    places+=(unsigned long)made;places_refused+=(unsigned long)(copies-made);
    if(made)AW_MwvmStateChanged();
    return 1;
}
/* --- AIFollowCell, AIEscort, AIEscortCell and the followers through a door (v0.0.62, MWSCRIPT-POSITIONCELL-ACTORS-62;
 * the rules of OpenMW 0.51 aiextensions.cpp OpAiFollowCell / OpAiEscort / OpAiEscortCell, aifollow.cpp, aiescort.cpp
 * and actionteleport.cpp getFollowers, our own code). The packages run on the ambient tables (aw_ambient.c
 * AW_AmbientPackage). When a door, a travel or a region map's load takes the player away, each follower of the player
 * within 800 original units goes along: its package is kept to be applied where it arrives, its entity block kept for
 * the session (from the loaded map's entities, or for an outdoor actor from the CHIM frame map it was joined from), and
 * once the player stands in the new place it is spawned beside the player there, its row of the world change list
 * saying so (aw_actors.c AW_ActorsArriveHere), its own script attached again. A follower's VISI row of any room
 * (compiled for every AIFollow / AIFollowCell of the player) spawns it again in a room it was left in or saved in. */
static unsigned long escorts,escorts_refused,cell_follows,cell_follows_refused,crossed,crossed_lost;
#define CROSSING 8
static uint32_t crossing[CROSSING];static int crossing_count;
int (*aw_mwscript_package)(struct edict_s *e,struct edict_s *target,int kind,float hours,const float *point,long place);
int (*aw_mwscript_followers)(struct edict_s *player,struct edict_s **out,int max);
/* an actor of this map by its id (the player: "player"), as AIFollow names its target */
static edict_t *named_actor(const char *who){
    int i;
    if(!who)return NULL;
    if(!Q_strcasecmp((char *)who,"player"))return sv_player;
    for(i=1;i<sv.num_edicts;i++){
        edict_t *x=EDICT_NUM(i);eval_t *v;
        if(x->free || !(v=field_source(x)) || !v->string)continue;
        if(!Q_strcasecmp(pr_strings+v->string,(char *)who))return x;
    }
    return NULL;
}
static int ai_package(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                      const unsigned char *strings,int nstrings){
    vec3_t at,point;edict_t *e,*t;int n=locate(instance,target,at),i,cell=function!=AWF_AIESCORT;
    int follow=function==AWF_AIFOLLOWCELL;long place=0;
    unsigned long *ok=follow?&cell_follows:&escorts,*refused=follow?&cell_follows_refused:&escorts_refused;
    e=n>0?edict_of(n):NULL;
    if(count<(cell?6:4) || !e || e->free || e==sv_player || !is_actor(e) || !aw_mwscript_package ||
       !(t=named_actor(call_string(strings,nstrings,0)))){(*refused)++;return 1;}
    if(cell){
        /* the compiler's carried form: duration, x y z (a room: its map's own units), kind, the room's number */
        place=numbers[4].i==AWM_MOVE_ROOM && numbers[5].i>0?(long)numbers[5].i:-1;
        for(i=0;i<3;i++)point[i]=numbers[1+i].f;
        if(place<0 && !follow){
            /* AIEscortCell outdoors: the original's units, converted for the map it is in */
            float game[3];for(i=0;i<3;i++)game[i]=point[i];
            if(!AW_SourceToWorld(sv.name,game,point))for(i=0;i<3;i++)point[i]=game[i]/4.0f+room_shift[i];
        }
    }else{
        /* AIEscort TARGET DURATION X Y Z: the original's units, converted for the map it is in (as AIFollow's) */
        float game[3];for(i=0;i<3;i++)game[i]=numbers[1+i].f;
        if(!AW_SourceToWorld(sv.name,game,point))for(i=0;i<3;i++)point[i]=game[i]/4.0f+room_shift[i];
    }
    if(aw_mwscript_package(e,t,follow?3:2,numbers[0].f,point,place))(*ok)++;else (*refused)++;
    return 1;
}
/* FOLLOWER-STANDS-AFTER-DOOR-74, FOLLOWER-ARRIVES-IN-PLAYER-WAY-74: where follower K of N that came along stands when it
 * arrives, its feet in OUT; 0 when no spot behind the player will do (it then shares the player's own spot, below).
 * OpenMW 0.51 (actionteleport.cpp teleport) moves every follower to the door's destination itself, the player's spot,
 * and lets the two walk apart: an overlapping actor stops only a move toward its middle
 * (mwphysics/actorconvexcallback.cpp), the stuck test leaves actor contacts out (movementsolver.cpp unstuck), a
 * follower within its distance stands (aifollow.cpp) and never steps aside ('NPCs avoid collisions' is off by default,
 * mwmechanics/actors.cpp predictAndAvoidCollisions). Here it stands where the player never has to pass it: its box
 * wholly behind the player's box along the way the player faces (the two boxes apart on that line), so no step ahead
 * or to either side meets it. Straight behind first (side by side when several), 40 units out, then nearer (32, 24, 16),
 * then turned 22.5, 45 and 67.5 degrees to either side; the first spot where a person stands, tested with the hull
 * every actor walks with (world.qc aw_npc_floor: -7.32 -7.12 0 .. 7.32 7.12 33.25) on a walkable floor within a step of
 * the player's feet, with nothing between it and the player's middle (never past the door), and clear of every other
 * follower of this crossing. Never beside or ahead: in the Foreign Quarter Lower Waistworks the player arrives at
 * 1408 1024 facing south into the wall of a corner alcove, the door back (1392..1424 1056) behind him, the corridor
 * west the only way on; the v0.0.74-dev9 rule (behind, else beside, else ahead, 40 out) put Huleeya 40 units west in
 * that corridor (1368 1024), where a person's middle has a band of 23 units (1012 to 1036) and the player cannot pass
 * her; now she stands 16 units straight behind him (1408 1040), between him and the door. Before v0.0.74-dev9 the spot
 * was 40 units straight behind, tested as a point, past that door (1408 1064). Cost: at most 28 spots of two traces
 * each, per follower; a spot that cannot lie wholly behind is skipped before its traces. Every direction, the way the
 * player faces included, is a heading of the fan table (aw_path_fan, 11.25-degree steps), never the C library's sine and
 * cosine: they reach FPU instructions the 68040 does not have (ENGINE-FPU-UNIMPL-31; the engine build's check refused
 * them here, gate 18098). */
static int facing_fan(float yaw){   /* the fan heading nearest the way YAW (degrees) faces */
    int h=(int)((yaw+180.0f)*AW_PATH_FAN/360.0f+0.5f)+AW_PATH_FAN/2;   /* behind, as the fan was always read, turned */
    h%=AW_PATH_FAN;
    return h<0?h+AW_PATH_FAN:h;
}
static int arrival_spot(edict_t *p,int k,int n,vec3_t taken[],int ntaken,vec3_t out){
    static const signed char turn[]={0,2,-2,4,-4,6,-6};   /* fan steps (11.25 degrees) from straight behind */
    static const float out_to[]={40,32,24,16};            /* units out from the player's middle, the farthest first */
    vec3_t mins,maxs,spot,start,end;trace_t tr;
    float feet=p->v.origin[2]+p->v.mins[2],face[2],back,dx,dy;
    int c,r,j,h,ahead=facing_fan(p->v.angles[1]),behind=ahead+AW_PATH_FAN/2+(k*2-(n-1))*2;
    mins[0]=-AW_PERSON_HALF_X;mins[1]=-AW_PERSON_HALF_Y;mins[2]=0;
    maxs[0]=AW_PERSON_HALF_X;maxs[1]=AW_PERSON_HALF_Y;maxs[2]=AW_PERSON_TOP;
    face[0]=aw_path_fan[ahead][0]/(float)AW_PATH_FAN_RADIUS;face[1]=aw_path_fan[ahead][1]/(float)AW_PATH_FAN_RADIUS;
    /* how far behind the player's middle, along the way it faces, a person's middle stands at the least for its box to
     * be wholly behind the player's: the person's box reaches this far forward of its middle, the player's this far
     * back of his */
    back=AW_PERSON_HALF_X*(face[0]<0?-face[0]:face[0])+AW_PERSON_HALF_Y*(face[1]<0?-face[1]:face[1])
        -(face[0]>0?p->v.mins[0]:p->v.maxs[0])*face[0]-(face[1]>0?p->v.mins[1]:p->v.maxs[1])*face[1];
    for(c=0;c<(int)(sizeof(turn)/sizeof(turn[0]));c++)for(r=0;r<(int)(sizeof(out_to)/sizeof(out_to[0]));r++){
        h=(behind+turn[c])%AW_PATH_FAN;if(h<0)h+=AW_PATH_FAN;
        spot[0]=p->v.origin[0]+aw_path_fan[h][0]*out_to[r]/AW_PATH_FAN_RADIUS;
        spot[1]=p->v.origin[1]+aw_path_fan[h][1]*out_to[r]/AW_PATH_FAN_RADIUS;
        if((spot[0]-p->v.origin[0])*face[0]+(spot[1]-p->v.origin[1])*face[1]>-back)continue;   /* not wholly behind */
        for(j=0;j<ntaken;j++){   /* clear of the boxes of the followers placed before it */
            dx=spot[0]-taken[j][0];dx=dx<0?-dx:dx;
            dy=spot[1]-taken[j][1];dy=dy<0?-dy:dy;
            if(dx<2*AW_PERSON_HALF_X && dy<2*AW_PERSON_HALF_Y)break;
        }
        if(j<ntaken)continue;
        /* on the player's side of every wall and door */
        VectorCopy(p->v.origin,start);VectorCopy(spot,end);end[2]=start[2];
        tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,p);
        if(tr.startsolid || tr.allsolid || tr.fraction<1)continue;
        /* standing room on a floor within a step of the player's feet */
        start[0]=end[0]=spot[0];start[1]=end[1]=spot[1];start[2]=feet+AW_PATH_STEP;end[2]=feet-AW_PATH_STEP;
        tr=SV_Move(start,mins,maxs,end,MOVE_NORMAL,p);
        if(tr.startsolid || tr.allsolid || tr.fraction>=1 || tr.plane.normal[2]<AW_WALKABLE_Z)continue;
        VectorCopy(tr.endpos,out);out[2]+=0.25f;   /* on its floor, as AW_NPCFloor sets an actor */
        return 1;
    }
    return 0;
}
/* ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76 (v0.0.76): the animation tables of what goes along through a door are kept
 * through the map change (aw_skel_release.c AW_SkelCrossing): each follower carried below, and the player's summons,
 * back at his side after the door (summons_tick); their models are flushed with the old area before the map change
 * gives back the tables no model uses, and they come only after it, so without this each table was read again from its
 * file at the arrival. Who goes along is unchanged. Ended at the arrival, or when another map loaded. */
void AW_SkelCrossing(edict_t *e);
void AW_SkelCrossingEnd(void);
static void carry_summons(void){
    int i;edict_t *e;
    for(i=0;i<SUMMONS;i++)
        if(summons[i].used && summons[i].owner==AW_ACTOR_PLAYER_REF && !(summons[i].dead_at>0) &&
           (e=summon_edict(&summons[i])))AW_SkelCrossing(e);
}
/* aw_scene.c: LEAVE 1 the next map loads (the followers' entities and packages kept), 0 the player stands there (they
 * arrive), -1 another map loaded (none come) */
static void followers(edict_t *p,int leave){
    int i,n,ntaken=0;vec3_t taken[CROSSING];
    if(leave<0){
        if(crossing_count)Con_Printf("Followers: %d carried left behind: another map loaded\n",crossing_count);
        crossing_count=0;AW_SkelCrossingEnd();return;
    }
    if(leave>0){
        edict_t *list[CROSSING];
        crossing_count=0;AW_SkelCrossingEnd();
        carry_summons();
        if(!p || !aw_mwscript_followers || !sv.worldmodel)return;
        n=aw_mwscript_followers(p,list,CROSSING);
        for(i=0;i<n;i++){
            eval_t *v=GetEdictFieldValue(list[i],"aw_ref");uint32_t ref=v && v->_float>0?(uint32_t)v->_float:0;
            unsigned long length;char map[64];
            if(!ref){Con_Printf("Followers: entity %d not carried: it has no reference\n",NUM_FOR_EDICT(list[i]));continue;}
            carry_text(ref);
            if(!carried_of(ref,&length) && AW_ActorsFrameMap(list[i],map,sizeof(map))){
                /* an outdoor actor: its entity from the frame map it was joined from */
                char *text=home_text(map,ref,&length);
                if(text){carry_copy(ref,text,length);free(text);}
            }
            if(carried_of(ref,&length)){
                crossing[crossing_count++]=ref;AW_SkelCrossing(list[i]);
                Con_Printf("Followers: ref %lu carried (its entity, %lu bytes)\n",(unsigned long)ref,length);
            }else{crossed_lost++;Con_Printf("Followers: ref %lu lost: no entity of it to carry\n",(unsigned long)ref);}
        }
        return;
    }
    for(i=0;i<crossing_count;i++){
        uint32_t ref=crossing[i];unsigned long length=0;const char *text=carried_of(ref,&length);edict_t *e;vec3_t spot;
        float yaw=p->v.angles[1];int no_room;unsigned long attached=attach_edicts,refused=attach_refused;eval_t *v;
        if(!text){crossed_lost++;Con_Printf("Followers: ref %lu lost: its carried entity is gone\n",(unsigned long)ref);continue;}
        /* behind the player where a person stands (arrival_spot), else on the player's own spot, where OpenMW puts every
         * follower, its middle one unit back of the player's along the way he faces: the two walk apart as in OpenMW
         * (world.c AW_BodyOverlap stops only a move toward the other's middle, so every step of the player ahead or
         * aside passes it), and the arrival's step off an overlapping body (aw_scene.c arrival_step_off, the directions
         * away from the body first) moves the player ahead of it, never past it; chosen before its row is written, so
         * the row and the entity agree (the row places it again at the room's first tick, aw_actors.c ApplyLoaded: the
         * fallback moved the entity alone before, and the row put it back behind the player) */
        no_room=!arrival_spot(p,i,crossing_count,taken,ntaken,spot);
        if(no_room){   /* one unit back along the fan heading the player faces (facing_fan: no library trigonometry) */
            int ahead=facing_fan(yaw);
            VectorCopy(p->v.origin,spot);spot[2]+=p->v.mins[2]+0.25f;
            spot[0]-=aw_path_fan[ahead][0]/(float)AW_PATH_FAN_RADIUS;spot[1]-=aw_path_fan[ahead][1]/(float)AW_PATH_FAN_RADIUS;
        }
        VectorCopy(spot,taken[ntaken]);ntaken++;
        if(!AW_ActorsArriveHere(ref,spot,yaw)){
            crossed_lost++;Con_Printf("Followers: ref %lu lost: its row could not be moved here\n",(unsigned long)ref);continue;}
        AW_MwvmStateChanged();
        if(!(e=AW_ActorsSpawnVisitor(text,length))){
            crossed_lost++;Con_Printf("Followers: ref %lu lost: it could not be spawned here\n",(unsigned long)ref);continue;}
        edict_refs_refresh();
        attach_visitor(ref,NUM_FOR_EDICT(e),e);
        crossed++;
        v=field_source(e);
        Con_Printf("Followers: %s (ref %lu) arrived at %.0f %.0f %.0f%s; its script %s\n",
                   v && v->string?pr_strings+v->string:"?",(unsigned long)ref,e->v.origin[0],e->v.origin[1],
                   e->v.origin[2],no_room?" (the player's spot: no room behind)":"",
                   attach_edicts>attached?"attached":attach_refused>refused?"could not attach":"none here");
    }
    crossing_count=0;AW_SkelCrossingEnd();
}
/* The player's control switches (v0.0.62, MWSCRIPT-PLAYER-CONTROL-62; OpenMW 0.51 controlextensions.cpp OpSetControl
 * and OpGetDisabled, miscextensions.cpp OpEnableTeleporting and OpEnableLevitation): the function's switch bit, set
 * on, off, or read; 0 for any other function. A reference before the call (player->DisablePlayerControls) changes
 * nothing: the switches are the player's. Kept in saved games (aw_story.c, the "amiwind:controls" named fact). */
static unsigned long control_calls,control_refused;
static int control_function(int function,int *verb){
    static const struct {short fn;short verb;short bit;} rows[]={
        {AWF_DISABLEPLAYERCONTROLS,0,AW_CONTROL_PLAYER},{AWF_ENABLEPLAYERCONTROLS,1,AW_CONTROL_PLAYER},
        {AWF_GETPLAYERCONTROLSDISABLED,2,AW_CONTROL_PLAYER},
        {AWF_DISABLEPLAYERFIGHTING,0,AW_CONTROL_FIGHTING},{AWF_ENABLEPLAYERFIGHTING,1,AW_CONTROL_FIGHTING},
        {AWF_GETPLAYERFIGHTINGDISABLED,2,AW_CONTROL_FIGHTING},
        {AWF_DISABLEPLAYERJUMPING,0,AW_CONTROL_JUMPING},{AWF_ENABLEPLAYERJUMPING,1,AW_CONTROL_JUMPING},
        {AWF_GETPLAYERJUMPINGDISABLED,2,AW_CONTROL_JUMPING},
        {AWF_DISABLEPLAYERLOOKING,0,AW_CONTROL_LOOKING},{AWF_ENABLEPLAYERLOOKING,1,AW_CONTROL_LOOKING},
        {AWF_GETPLAYERLOOKINGDISABLED,2,AW_CONTROL_LOOKING},
        {AWF_DISABLEPLAYERMAGIC,0,AW_CONTROL_MAGIC},{AWF_ENABLEPLAYERMAGIC,1,AW_CONTROL_MAGIC},
        {AWF_GETPLAYERMAGICDISABLED,2,AW_CONTROL_MAGIC},
        {AWF_DISABLEPLAYERVIEWSWITCH,0,AW_CONTROL_VIEWSWITCH},{AWF_ENABLEPLAYERVIEWSWITCH,1,AW_CONTROL_VIEWSWITCH},
        {AWF_GETPLAYERVIEWSWITCHDISABLED,2,AW_CONTROL_VIEWSWITCH},
        {AWF_DISABLEVANITYMODE,0,AW_CONTROL_VANITY},{AWF_ENABLEVANITYMODE,1,AW_CONTROL_VANITY},
        {AWF_GETVANITYMODEDISABLED,2,AW_CONTROL_VANITY},
        {AWF_DISABLETELEPORTING,0,AW_CONTROL_TELEPORTING},{AWF_ENABLETELEPORTING,1,AW_CONTROL_TELEPORTING},
        {AWF_DISABLELEVITATION,0,AW_CONTROL_LEVITATION},{AWF_ENABLELEVITATION,1,AW_CONTROL_LEVITATION}};
    int i;
    for(i=0;i<(int)(sizeof(rows)/sizeof(rows[0]));i++)if(rows[i].fn==function){*verb=rows[i].verb;return rows[i].bit;}
    return 0;
}
/* --- the small functions (v0.0.62, MWSCRIPT-SMALL-FUNCTIONS-62; the rules of OpenMW 0.51 named at each, our own code).
 * Angles and moves act on an object with an entity (an NPC, a creature, a door or an object the map keeps as an edict);
 * CHIM scenery without one cannot turn or move yet (counted, as Rotate). Cost: per call a few comparisons and at most
 * one link of the entity; GetDetected and GetLOS one world trace each; nothing resident but the tables below (32
 * starting places of 36 bytes, 16 knockdowns of 16; aw_crime.c 16 awareness rolls of 16: 1,664 bytes). */
static unsigned long transforms,transforms_missed,detections,detections_yes,sightings,knockouts,wakeups;
static void crime_thief(aw_crime_thief_t *t);
static int crime_witness(edict_t *e,aw_crime_witness_t *w);
static float fatigue_term_of(float current,float maximum);
static int disposition_weapon_drawn(void);
/* the object a transform call names: its entity, or NULL (counted as missed) */
static edict_t *transform_entity(int instance,int target){
    vec3_t at;int n=locate(instance,target,at);edict_t *e=n>0?edict_of(n):NULL;
    return !e || e->free?NULL:e;
}
static edict_t *transform_target(int instance,int target){
    edict_t *e=transform_entity(instance,target);
    if(!e)transforms_missed++;
    return e;
}
/* WORLD-BUTTONS-62: the reference a transform call names (the call's own object, or the named one), 0 for the
 * player or none; a CHIM placement without an entity moves through the movers table (aw_hinged_door.c) */
static unsigned long mover_moves;
static uint32_t transform_reference(int instance,int target){
    aw_mwvm_instance_t *in;
    if(target==AW_MWVM_PLAYER)return 0;
    if(target==AW_MWVM_SELF){in=AW_MwvmInstance(instance);return in?in->reference:0;}
    return AW_MwvmObjectReference(target);
}
/* MWSCRIPT-ROTATE-NO-ENTITY-59 (v0.0.70), aw_hinged_door.c (declared here, not in aw_hinged_door.h: the CHIM world's
 * stage key reads that header): a placement a script names becomes a mover at its first call; the touch tests */
int AW_MoverAdopt(unsigned reference,const float *near);
int AW_MoverAngles(unsigned reference,float *out);
int AW_PlacementTouches(unsigned reference,const float *near,edict_t *who,int standing);
/* MWSCRIPT-ROTATE-PLACED-ITEM-72 (aw_placed.c; declared there and here, not in aw_placed.h): a drawn placed item turns,
 * and the count of such turns (aw_mwscript_status) */
int AW_PlacedTurn(unsigned reference,const float *d);
static unsigned long placed_turns;
/* where the call's own object stands (its attach origin, map units), NULL for a named one */
static const float *self_origin(int instance,int target){
    aw_mwvm_instance_t *in=target==AW_MWVM_SELF?AW_MwvmInstance(instance):NULL;
    return in?in->origin:NULL;
}
/* the reference of a transform call's object when it is a mover now: an M row of the door table, or a placement the
 * loaded CHIM room draws or, outdoors, the streamed frame draws where the script's object stands (its attach origin:
 * the swinging signs of SignRotate, the crates of Float), which becomes one at its script's first call (OpenMW 0.53
 * moves and turns any reference of the loaded cell: transformationextensions.cpp OpRotate, OpMove, OpMoveWorld,
 * OpSetPos, OpSetAngle); 0 none */
static uint32_t mover_reference(int instance,int target){
    uint32_t ref=transform_reference(instance,target);
    return ref && AW_MoverAdopt(ref,self_origin(instance,target))?ref:0;
}
/* MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69: WHO stands on (STANDING) or touches the call's object, a placement without an
 * entity, by the placement's own collision (aw_hinged_door.c AW_PlacementTouches). A script's own object first by its
 * attach origin: one farther than TOUCH_REACH map units (the largest such placement, the Clockwork City's tenderizer,
 * reaches 273 from its origin with the player's box) is not even looked up, so the scripted objects of a room cost a
 * subtraction a frame each while nobody is near them. */
#define TOUCH_REACH 512.f
static int placement_touch(int instance,int target,edict_t *who,int standing){
    uint32_t ref=transform_reference(instance,target);const float *at=self_origin(instance,target);vec3_t d;
    if(!ref || !who || who->free)return 0;
    if(at){VectorSubtract(who->v.origin,at,d);if(DotProduct(d,d)>TOUCH_REACH*TOUCH_REACH)return 0;}
    return AW_PlacementTouches(ref,at,who,standing);
}
/* OpenMW 0.53 OpMove and OpMoveWorld (transformationextensions.cpp 750, 785, moveStandingActors): the actors standing on
 * a moving object go along with it (an elevator, a platform), the player and every person or creature; here for a
 * mover placement REF that moves by DIFF, before it moves (who stands on it where it is now). The edicts within
 * TOUCH_REACH of where it stands only. */
static int is_actor(const edict_t *e);
static unsigned long carried_standing;
static void carry_standing(uint32_t ref,const vec3_t diff){
    int i;edict_t *e;vec3_t at,d;
    if(!sv.active || !AW_MoverOrigin(ref,at))return;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || (e!=sv_player && !is_actor(e)) || e->v.movetype==MOVETYPE_NOCLIP || AW_Vanished(e))continue;
        VectorSubtract(e->v.origin,at,d);
        if(DotProduct(d,d)>TOUCH_REACH*TOUCH_REACH)continue;
        if(e==sv_player && !((int)e->v.flags&FL_ONGROUND))continue;
        if(!AW_PlacementTouches(ref,at,e,1))continue;
        VectorAdd(e->v.origin,diff,e->v.origin);SV_LinkEdict(e,false);carried_standing++;
    }
}
/* MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 (OpenMW 0.53 worldimp.cpp 2397-2463 hurtStandingActors, hurtCollidingActors:
 * not in menus; every living actor standing on the object, or colliding with it, loses health a second times the
 * frame's duration; not the player in god mode): the call's object a placement without an entity, HURT this frame's
 * loss. The player through the world's damage (aw_combat.c AW_CombatHurtPlayer: god mode holds it), a person or a
 * creature on its record (actor_world_hurt). 1 when the player was hurt. Cost: per call one distance a living edict
 * (placement_touch skips those out of reach), one trace against the placement alone for each near one. */
static unsigned long placement_hurts;
static int hurt_touching(int instance,int target,int standing,float hurt,const char *cause){
    int i,player=0;edict_t *e;
    if(!sv.active || !(hurt>0))return 0;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || (e!=sv_player && !is_actor(e)))continue;
        if(e==sv_player){
            if(e->v.health<=0 || (standing && !((int)e->v.flags&FL_ONGROUND)) || !placement_touch(instance,target,e,standing))
                continue;
            AW_CombatHurtPlayer(hurt,cause);player=1;placement_hurts++;
        }else if(placement_touch(instance,target,e,standing) && actor_world_hurt(e,hurt)>=0)placement_hurts++;
    }
    return player;
}
/* SetAtStart (OpenMW transformationextensions.cpp OpSetAtStart: the reference back at its placed position and
 * rotation): a script's first change of an object's place or angles keeps where the map put it, until the next map */
#define STARTS 32
static struct {uint32_t ref;int entity,map;vec3_t origin,angles;} starts[STARTS];static int start_next;
static int start_find(edict_t *e){
    int i,n=NUM_FOR_EDICT(e);
    for(i=0;i<STARTS;i++)if(starts[i].map==attached_map && starts[i].entity==n && starts[i].ref)return i;
    return -1;
}
/* ENGINE-FLOAT-INT-STORE-CLOBBER-72: the reference of a float field as an integer, returned in a register, never
 * converted straight into a table slot: the 68040 build's float-to-integer conversion stored into starts[i].ref used its
 * own FPCR scratch register as the slot's index, so every kept reference went to the first slot and SetAtStart found
 * none of the others (tools/check_fpcr_store_clobber.py refuses that code in the engine build) */
#if defined(__GNUC__)
#define START_APART __attribute__((noinline))
#else
#define START_APART
#endif
static START_APART uint32_t start_ref_of(float f){return (uint32_t)f;}
static void start_keep(edict_t *e){
    eval_t *v;int i;uint32_t ref;
    if(e==sv_player || start_find(e)>=0 || !(v=field_ref(e)) || v->_float<=0)return;
    ref=start_ref_of(v->_float);
    i=start_next;start_next=(start_next+1)%STARTS;
    starts[i].ref=ref;starts[i].entity=NUM_FOR_EDICT(e);starts[i].map=attached_map;
    VectorCopy(e->v.origin,starts[i].origin);VectorCopy(e->v.angles,starts[i].angles);
}
/* WORLD-OBJECT-STATE-NOT-SAVED-59: a map's first tick puts every object a script moved, turned or scaled where its kept place
 * says (its MOVED row's place and position on this map, its yaw, its pose); its game data's place is noted first, so
 * SetAtStart still finds it. Hidden objects (taken, disabled) and actors are left as they are. */
static void poses_attach(void){
    int i,k;edict_t *e;aw_ledger_row_t *r;vec3_t local;aw_ledger_pose_t p;eval_t *s;
    if(!aw_ledger_on || !aw_ledger.count)return;
    for(i=0;i<edict_ref_count;i++){
        if((k=AW_LedgerFind(&aw_ledger,edict_refs[i].ref))<0)continue;
        r=&aw_ledger.row[k];
        if(!(r->fields&AW_LEDGER_MOVED) || !r->extra || (r->fields&(AW_LEDGER_TAKEN|AW_LEDGER_DISABLED)))continue;
        e=edict_of(edict_refs[i].entity);
        if(!e || e->free || e==sv_player || is_actor(e))continue;
        if(!AW_PlacedLocal(r->at,r->where,r->extra->position,local))continue;   /* its kept place is on another map */
        start_keep(e);
        VectorCopy(local,e->v.origin);e->v.angles[1]=r->extra->yaw;
        if(AW_LedgerPose(&aw_ledger,r->key,&p)){
            e->v.angles[0]=p.pitch;e->v.angles[2]=p.roll;
            if((s=GetEdictFieldValue(e,"aw_scale"))!=NULL)s->_float=p.scale;
        }
        SV_LinkEdict(e,false);poses_applied++;
    }
}
/* the player standing on E goes with it (OpenMW moveStandingActors: elevators) */
static void move_by(edict_t *e,const vec3_t diff){
    start_keep(e);
    if(sv_player && e!=sv_player && ((int)sv_player->v.flags&FL_ONGROUND) && PROG_TO_EDICT(sv_player->v.groundentity)==e){
        VectorAdd(sv_player->v.origin,diff,sv_player->v.origin);SV_LinkEdict(sv_player,false);
    }
    VectorAdd(e->v.origin,diff,e->v.origin);SV_LinkEdict(e,false);transforms++;pose_keep(e);
}
static int actor_like(const edict_t *e){return e==sv_player || is_actor(e);}
/* ForceSneak / ClearForceSneak / GetForceSneak (v0.0.62, MWSCRIPT-GAP-FUNCTIONS-62; OpenMW controlextensions.cpp
 * OpSetMovementFlag, OpClearMovementFlag, OpGetForceSneak; creaturestats.cpp getStance: the forced flag makes the
 * actor sneak): the player's flag is aw_move.c's (the stance itself), an NPC's a reference in this short list, read by
 * the detection as the NPC sneaking and, since v0.0.76, by the send (its sneak gaits and idlesneak) and its walk (the
 * sneak's speed): AW_MwscriptForcedSneak. Kept in saved games (the AWFS block, forced_export), as OpenMW keeps the
 * movement flags. */
#define FORCED 32
static uint32_t forced_sneak[FORCED];
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: how many NPCs the list holds (forced_sneak_count after every change), so the ask
 * for every actor the send drives (AW_MwscriptForcedSneak) is one test while a script forces none */
static int forced_sneak_n;
static void forced_sneak_count(void){int i;for(forced_sneak_n=i=0;i<FORCED;i++)forced_sneak_n+=forced_sneak[i]!=0;}
static unsigned long forced_calls,forced_refused;
static unsigned long moon_calls,equipped_calls,equipped_missed;   /* v0.0.63, MWSCRIPT-GAPS-63 */
/* ForceRun / ClearForceRun / GetForceRun (v0.0.63, MWSCRIPT-GAPS-63; OpenMW controlextensions.cpp OpSetMovementFlag,
 * OpClearMovementFlag, OpGetForceRun): the player's flag is aw_move.c's (the player runs), an NPC's a reference in the
 * same kind of short list, read by the ambient tables' walk as the NPC running (AW_MwscriptForcedRun); kept in saved
 * games (the AWRN block) */
static uint32_t forced_run[FORCED];
/* GetAttacked (v0.0.63, MWSCRIPT-GAPS-63; OpenMW statsextensions.cpp OpGetAttacked, CreatureStats::getAttacked, set by
 * actorAttacked): the actors the player attacked (aw_combat.c aw_combat_attacked), a short list by reference; an entry
 * holds while the actor's fight goes on and goes when it ends (the combat layer fights the player only, so no other
 * actor attacks one). Not saved: a load ends every fight. */
#define ATTACKED 16
static uint32_t attacked[ATTACKED];static int attacked_next;
/* The werewolf set (v0.0.63, MWSCRIPT-GAPS-63; OpenMW 0.51 statsextensions.cpp OpSetWerewolf, OpIsWerewolf,
 * OpSetWerewolfAcrobatics, OpGetWerewolfKills; mechanicsmanagerimp.cpp setWerewolf, applyWerewolfAcrobatics;
 * player.cpp setWerewolfStats / restoreStats): the player's form with his own attributes and skills kept while the
 * werewolf's (the game settings fWerewolf*, handed by the compiler) stand, every item taken off; the NPCs a script
 * turned (a short list by reference); the werewolf kills. Kept in saved games (the AWWF block). Since v0.0.68
 * (WEREWOLF-BODY-63) the player's change is the original's whole setWerewolf (were_player_change below, the rules in
 * aw_were_rules.c): every route runs that one function, and the werewolf robe it puts in the robe slot is what draws
 * the werewolf's body and arms (aw_view.c). An NPC a script turns keeps its own body (the list only).
 * NPC-WEREWOLF-NO-MODEL-66 (v0.0.68): an NPC a script turned is drawn with the player's werewolf set (aw_view.c, its
 * frames on the werewolf's table: aw_animkit.c AW_AnimPickPreSend) and holds nothing (aw_items.c); the list holds every
 * werewolf of the game at once (placed: the maze's 31, the ceremony's 10, the Skaal hunt's 7 and 2, Tharsten
 * Heart-Fang; by scripts: the wild hunt's 4, the bear hunt's; and the wilderness ones the levelled lists give: 16
 * refused the rest), as many as its saved block holds (255), kept packed and in the order turned (were_npc_n in use,
 * the first ones; when full, the one turned the longest ago goes, said), and a reference stays in it when its actor
 * dies (the corpse stays the werewolf: the original keeps the form). were_bloom: one bit per reference hash, so the
 * frame's ask for every actor on the map (AW_MwscriptWerewolfNpc) is one bit test for an actor not turned. */
#define WERE_NPCS 255
#define WERE_BIT(r) (((r)^((r)>>8)^((r)>>16)^((r)>>24))&255u)
static aw_were_t were;static uint32_t were_npc[WERE_NPCS];static int were_npc_n;
static unsigned char were_bloom[32];static unsigned long were_npc_dropped;
static void were_bloom_build(void){
    int i;memset(were_bloom,0,sizeof(were_bloom));
    for(i=0;i<were_npc_n;i++)were_bloom[WERE_BIT(were_npc[i])>>3]|=(unsigned char)(1u<<(WERE_BIT(were_npc[i])&7u));
}
static unsigned long were_calls;
static aw_were_report_t were_last;   /* the last change of form (were_player_change), for dbg werewolf */
static int were_seen_last;   /* its witnesses (WEREWOLF-TRANSFORM-RULES-PARTIAL-68): 0 none, 1 seen, 2 and reported */
static unsigned long were_robes_missing;
static void forced_reset(void){
    memset(&were,0,sizeof(were));memset(were_npc,0,sizeof(were_npc));were_npc_n=0;were_bloom_build();aw_move_werewolf=0;
    memset(&were_last,0,sizeof(were_last));   /* WEREWOLF-BODY-63: a new game reports no change of the last one */
    were_seen_last=0;
    memset(attacked,0,sizeof(attacked));attacked_next=0;
    memset(forced_sneak,0,sizeof(forced_sneak));aw_move_force_sneak=0;forced_sneak_n=0;
    memset(forced_run,0,sizeof(forced_run));aw_move_force_run=0;
}
static int forced_find(uint32_t ref){int i;for(i=0;ref && i<FORCED;i++)if(forced_sneak[i]==ref)return i;return -1;}
static int forced_run_find(uint32_t ref){int i;for(i=0;ref && i<FORCED;i++)if(forced_run[i]==ref)return i;return -1;}
static int forced_run_export(unsigned char *out,int capacity){   /* aw_forced_rules.c */
    uint32_t refs[FORCED];int i,n=0;
    for(i=0;i<FORCED;i++)if(forced_run[i])refs[n++]=forced_run[i];
    return AW_ForcedRunPack(out,capacity,aw_move_force_run,refs,n);
}
static int forced_run_import(const unsigned char *p,int bytes){
    int player,n,k;
    memset(forced_run,0,sizeof(forced_run));aw_move_force_run=0;
    if((k=AW_ForcedRunUnpack(p,bytes,&player,forced_run,FORCED,&n))<0){memset(forced_run,0,sizeof(forced_run));return -1;}
    aw_move_force_run=player;
    return k;
}
/* the ambient tables' walk (aw_ambient.c walk_speed): 1 when a script forced E to run */
int AW_MwscriptForcedRun(struct edict_s *e){return forced_run_find(ref_of_edict(e))>=0;}
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 (aw_animkit.c drive and aw_ambient.c walk_speed, which declare it): 1 when a
 * script's ForceSneak holds the NPC E sneaking (OpenMW 0.53 creaturestats.cpp getStance: Stance_Sneak is the sneak
 * flag or Flag_ForceSneak; read, not copied): the send plays its sneak gaits and idlesneak by its motion and weapon,
 * its walk is the sneak's. Before, only the detection read the flag (detect_thief), so the actor walked upright. */
int AW_MwscriptForcedSneak(struct edict_s *e);
int AW_MwscriptForcedSneak(struct edict_s *e){return forced_sneak_n>0 && forced_find(ref_of_edict(e))>=0;}
/* QUEST-VERDICT-FIGHT-KILLER-UNREAD-76 (aw_events.h): dbg events death binds it while on; NULL: off */
void (*aw_event_player_kill)(struct edict_s *e);
static void were_kill_hook(edict_t *e){
    /* OpenMW actors.cpp: the player kills an NPC while he is a werewolf: one more werewolf kill */
    if(were.player && e && !strcmp(pr_strings+e->v.classname,"aw_npc") && were.kills<0xFFFF){were.kills++;AW_MwvmStateChanged();}
    /* every kill of the player's own (aw_combat.c: his blow, shot or harmful spell) named while dbg events death
     * is on (QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: a quest fight's verdict reads who killed the foe) */
    if(aw_event_player_kill)aw_event_player_kill(e);
}
static int were_export(unsigned char *out,int capacity){
    /* NPC-WEREWOLF-NO-MODEL-66: the list is packed (no copy on the stack: 255 references) */
    return AW_WerePack(out,capacity,&were,were_npc,were_npc_n);
}
static int were_import(const unsigned char *p,int bytes){
    int n,k;
    memset(&were,0,sizeof(were));memset(were_npc,0,sizeof(were_npc));were_npc_n=0;were_bloom_build();
    if((k=AW_WereUnpack(p,bytes,&were,were_npc,WERE_NPCS,&n))<0){memset(&were,0,sizeof(were));memset(were_npc,0,sizeof(were_npc));return -1;}
    were_npc_n=n;were_bloom_build();   /* NPC-WEREWOLF-NO-MODEL-66: the block's list is packed (were_export) */
    aw_move_werewolf=were.player;
    return k;
}
static int were_npc_find(uint32_t ref){int i;for(i=0;ref && i<were_npc_n;i++)if(were_npc[i]==ref)return i;return -1;}
/* NPC-WEREWOLF-NO-MODEL-66 (v0.0.68): a reference into the list (at its end) or out of it (the later ones moved up), the
 * order kept; a full list lets the one turned the longest ago go first (said) */
static void were_npc_set(uint32_t ref,int set){
    int i=were_npc_find(ref);
    if(set && i<0){
        if(were_npc_n>=WERE_NPCS){
            Con_DPrintf("MWScript: %d werewolf NPCs kept already: the one turned the longest ago (%lu) is no longer one\n",
                        WERE_NPCS,(unsigned long)were_npc[0]);
            memmove(were_npc,were_npc+1,(size_t)(WERE_NPCS-1)*sizeof(were_npc[0]));were_npc_n--;were_npc_dropped++;
        }
        were_npc[were_npc_n++]=ref;
    }else if(!set && i>=0){
        memmove(were_npc+i,were_npc+i+1,(size_t)(were_npc_n-1-i)*sizeof(were_npc[0]));were_npc[--were_npc_n]=0;
    }else return;
    were_bloom_build();AW_MwvmStateChanged();
}
/* NPC-WEREWOLF-NO-MODEL-66: the NPCs a script turned, for their drawing (aw_animkit.c AW_AnimPickPreSend: their frames
 * on the werewolf's table; aw_view.c: the werewolf set) and their hands (aw_items.c: nothing held): how many, and
 * whether E is one; a packed list of at most WERE_NPCS, asked only while it holds any */
int AW_MwscriptWerewolfNpcs(void);
int AW_MwscriptWerewolfNpc(struct edict_s *e);
int AW_MwscriptWerewolfNpcs(void){return were_npc_n;}
static int player_is_werewolf(void){return aw_move_werewolf!=0;}   /* aw_talk.c's hook (NPC-WEREWOLF-TALK-OFFERED-68) */
int AW_MwscriptWerewolfNpc(struct edict_s *e){
    uint32_t r;
    if(!were_npc_n || !e || !(r=ref_of_edict(e)) || !(were_bloom[WERE_BIT(r)>>3]&(1u<<(WERE_BIT(r)&7u))))return 0;
    return were_npc_find(r)>=0;
}
/* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74, aw_actorstate.h aw_actor_werewolf): a character in werewolf form puts nothing on
 * (OpenMW 0.53 inventorystore.cpp add 139-160); its placed reference R, one bit test for one not turned */
static int werewolf_ref(uint32_t r){
    return were_npc_n && r && (were_bloom[WERE_BIT(r)>>3]&(1u<<(WERE_BIT(r)&7u))) && were_npc_find(r)>=0;
}
extern int (*aw_items_werewolf)(struct edict_s *actor);   /* aw_items.c: a turned NPC holds nothing (set below) */
/* aw_items.c: what an actor's own record has equipped, as held model paths (set below; items_held above) */
extern int (*aw_items_held)(struct edict_s *actor,char weapon[AW_ACTOR_HELD_PATH],char shield[AW_ACTOR_HELD_PATH]);
/* aw_items.c: the carriable light an actor's own record carries, and its light put out in water (set below; items_light
 * above; NPC-CARRIED-LIGHTS-ONLY-GUARDS-69) */
extern int (*aw_items_light)(struct edict_s *actor,char model[AW_ACTOR_HELD_PATH],int light[6]);
extern int (*aw_items_light_out)(struct edict_s *actor,int item);
/* v0.0.72 (ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69, CORPSE-WEAPON-GONE-AFTER-FIGHT-69): the held rows and their counts
 * (aw_items.c), a death in a fight with the held set in the hands and the laying of a saved death (aw_combat.c);
 * declared here, not in aw_items.h or aw_combat.h (build stages read them); set below */
extern int (*aw_items_held_rows)(struct edict_s *actor,int rows[2],int left[2]);
extern void (*aw_combat_died_armed)(struct edict_s *e,int armed);
extern int (*aw_combat_lay_armed)(struct edict_s *e);
/* NPC-WEREWOLF-FIGHTS-ARMED-68 (v0.0.68): the hooks of the combat layer (aw_combat.c: a turned NPC fights with its claws,
 * the claws' multiplier now) and of the view (aw_view.c: a turned NPC drawn at its race's size, WEREWOLF-RACE-SCALE-68),
 * declared here, not in aw_combat.h (the CHIM world stage keys it); set in the init below */
extern int (*aw_combat_werewolf)(struct edict_s *e);
extern float (*aw_combat_claw_mult)(void);
extern int (*aw_combat_known_werewolf)(void);   /* the global PCKnownWerewolf (WEREWOLF-FORM-NO-REACTION-71) */
extern int (*aw_view_were_race)(int entity,char *race,int capacity,int *female);
/* The global WerewolfClawMult now (OpenMW 0.51 combat.cpp getHandToHandDamage 503-508 reads the global, not a setting,
 * at each blow: Bloodmoon's Dream of Hircine sets it from 25 to 35). Its index found by name once (the names' one read,
 * at a change of form or a load: never in a fight's frame) and kept while the scripts' globals are the same; the
 * original's own default global (25) when the game's scripts have none. */
static int claw_global=-1,claw_count=-2,known_global=-1;
static void claw_global_find(void){
    int g;
    if(!AW_MwvmLoaded())return;
    global_names_load();
    if(claw_count==global_count)return;
    claw_global=known_global=-1;claw_count=global_count;
    for(g=0;global_names && global_offsets && g<global_count;g++){
        if(global_offsets[g]<0)continue;
        if(same_id(global_names+global_offsets[g],"werewolfclawmult"))claw_global=g;
        else if(same_id(global_names+global_offsets[g],"pcknownwerewolf"))known_global=g;   /* WEREWOLF-FORM-NO-REACTION-71 */
    }
}
/* WEREWOLF-FORM-NO-REACTION-71 (aw_combat.c aw_combat_known_werewolf): the global PCKnownWerewolf now (Bloodmoon's: set
 * by a witness of a change of form, aw_crime.c AW_CrimeWerewolfSeen, and by its scripts WereChangeScript,
 * RitualTransform and Lycanthropycure). Asked by every person's aggro check about once a second: its index is found
 * with the claws' global by a walk of the names already in memory (the CharGenState sync reads them at the file's first
 * tick), never a file read here; then one read of the global by its index. 0 while the names are not read yet. */
static int pc_known_werewolf(void){
    int type=0;
    if(!AW_MwvmLoaded())return 0;
    if(claw_count!=global_count || global_count!=AW_MwvmGlobalCount()){
        if(!global_names || global_count!=AW_MwvmGlobalCount())return 0;
        claw_global_find();
    }
    if(known_global<0)return 0;
    AW_MwvmGlobalName(known_global,&type);
    return type==2?AW_MwvmGlobalFloat(known_global)!=0:AW_MwvmGlobalInt(known_global)!=0;
}
static float were_claw_mult(void){
    int type=0;
    if(claw_count!=global_count)claw_global_find();
    if(claw_global<0 || !AW_MwvmLoaded())return AW_WERE_CLAW_MULT_DEFAULT;
    AW_MwvmGlobalName(claw_global,&type);
    return type==2?AW_MwvmGlobalFloat(claw_global):(float)AW_MwvmGlobalInt(claw_global);
}
/* WEREWOLF-RACE-SCALE-68 (v0.0.68, aw_view.c aw_view_were_race): the race and sex of the record of the actor at ENTITY,
 * for a turned NPC's werewolf drawn at its race's size (OpenMW 0.51 mwclass/npc.cpp adjustScale 1082-1115: the NPC
 * record's race and sex scale it, whatever its form). One row read per record, kept (the maze's 31 werewolves share
 * one record), the race's name through the kept strings; 0 when the entity has no actor record or its record no race. */
#define RACE_ROWS 32
static struct {int row;uint16_t race;unsigned char female;} race_rows[RACE_ROWS];
static int race_rows_n,race_rows_next;static unsigned long race_row_reads;
static int actor_race(int entity,char *race,int capacity,int *female){
    edict_t *e;aw_actor_base_t b;int i,row;
    if(!sv.active || entity<=0 || entity>=sv.num_edicts || capacity<2 || !AW_MwscriptActors())return 0;
    e=EDICT_NUM(entity);
    if(e->free || (row=row_of_edict(e))==AW_ACTOR_NONE)return 0;
    for(i=0;i<race_rows_n && race_rows[i].row!=row;i++);
    if(i==race_rows_n){
        if(!AW_ActorBase(row,&b) || b.kind!=0)return 0;
        race_row_reads++;
        i=race_rows_n<RACE_ROWS?race_rows_n++:(race_rows_next++)%RACE_ROWS;
        race_rows[i].row=row;race_rows[i].race=b.race;race_rows[i].female=(unsigned char)((b.flags&AWR_FEMALE)!=0);
    }
    if(race_rows[i].race==AW_ACTOR_NONE || !read_string(race_rows[i].race,race,capacity) || !race[0])return 0;
    *female=race_rows[i].female;
    return 1;
}
/* WEREWOLF-BODY-63, WEREWOLF-TRANSFORM-RULES-PARTIAL-68 (v0.0.68): the player's change of form, the ONE function the
 * script's BecomeWerewolf and UndoWerewolf, the console's typed lines (console_werewolf, the function table) and dbg
 * werewolf on|off all reach (through host_call). The original's setWerewolf (OpenMW 0.51 mwmechanics/
 * mechanicsmanagerimp.cpp 1880-1937, read not copied): the readied spell put away first (1890-1892, a werewolf casts
 * nothing: the hands go down with it), then the state rules of aw_were_rules.c (the form, every item off, the hidden
 * werewolf robe added and worn, the temporary effects ended, the stats kept and set or given back), the player's record
 * stored; the inventory and magic windows are refused while the form holds (aw_worldui.c, aw_worldui_werewolf). The robe
 * in the robe slot is what draws the werewolf (aw_view.c). NUMBERS: the werewolf's settings as a script's line hands
 * them (tools/mwscript/codegen.py werewolf_settings). One catalogue read (the robe's row) per change, never per frame.
 * WEREWOLF-TRANSFORM-RULES-PARTIAL-68 (v0.0.69): the health times fWereWolfHealth (the image's line or the masters'
 * 2; aw_were_rules.c), and after the change, either way, its witnesses (1938-1976, aw_crime.c AW_CrimeWerewolfSeen):
 * seen, the player is a known werewolf (the global PCKnownWerewolf 1); reported, the bounty. */
static int crime_set_global(const char *name,int value);   /* below, CRIME-59 */
static void were_player_change(int set,const aw_mwcell_t *numbers,int count){
    aw_actor_t *p=player_record();aw_inventory_item_t robe;int32_t n[16];int i,have_robe=0;
    set=set!=0;
    if(were.player==set)return;                                   /* 1884-1886 */
    aw_were_health_mult=AW_CrimeWerewolfHealth();
    if(aw_magic_readied){                                          /* 1890-1892 */
        eval_t *g=sv_player?GetEdictFieldValue(sv_player,"aw_hand_goal"):NULL;
        aw_magic_readied=0;if(g)g->_float=0;
    }
    if(set){
        have_robe=AW_InventoryRead(AW_WERE_ROBE,&robe);
        if(!have_robe){
            were_robes_missing++;
            Con_Printf("Werewolf: no %s in this game's data (an image without Bloodmoon): the form holds, the body stays "
                       "the player's own.\n",AW_WERE_ROBE);
        }
    }
    if(count>16)count=16;
    for(i=0;i<count;i++)n[i]=numbers[i].i;
    /* DBG-GOLD-TRANSACTION-LOG-75: the werewolf form's robe given or taken (aw_were_rules.c) */
    AW_TX_CAUSE(("the werewolf form %s (its robe, %s)",set?"taken":"left",AW_WERE_ROBE));
    AW_WereChange(&were,set,&aw_state,have_robe?&robe:NULL,p,n,count,&were_last);
    AW_TX_CAUSE_END();
    if(p)player_store(p);
    aw_move_werewolf=were.player;were_calls++;AW_MwvmStateChanged();
    if((were_seen_last=AW_CrimeWerewolfSeen())>0)crime_set_global("PCKnownWerewolf",1);
}
/* aw_worldui.c (aw_worldui_werewolf): the player is a werewolf now */
static int were_form(void){return were.player;}
/* aw_worldui.c (aw_worldui_part): a classic room's brush part I (its walls and furniture are func_wall edicts, each model
 * around its own origin) with where it stands, for the map's plan (INTERIOR-MAP-SPLIT-INTO-GRID-75): 1 a part, 0 an
 * edict without a brush model (free, hidden, a point entity), -1 past the last */
static int map_part(int i,model_t **model,float *origin,float *angles){
    edict_t *e;int index;
    if(!sv.active || i<0 || i+1>=sv.num_edicts)return -1;
    e=EDICT_NUM(i+1);index=(int)e->v.modelindex;
    if(e->free || index<2 || index>=MAX_MODELS || !sv.models[index] || sv.models[index]->type!=mod_brush)return 0;
    *model=sv.models[index];VectorCopy(e->v.origin,origin);VectorCopy(e->v.angles,angles);
    return 1;
}
static void attacked_hook(edict_t *e){
    uint32_t ref=ref_of_edict(e);int i;
    if(!ref)return;
    for(i=0;i<ATTACKED;i++)if(attacked[i]==ref)return;
    attacked[attacked_next]=ref;attacked_next=(attacked_next+1)%ATTACKED;
}
static int attacked_now(edict_t *e){
    uint32_t ref=ref_of_edict(e);int i;const aw_fighter_t *f;
    for(i=0;ref && i<ATTACKED;i++)if(attacked[i]==ref){
        if((f=AW_CombatFighter(e))!=NULL && !f->dead)return 1;
        if(!f){attacked[i]=0;return 0;}   /* the fight ended: the flag goes */
        return 1;                         /* dead: still the one that was attacked */
    }
    return 0;
}
/* Saved games (v0.0.62): "AWFS" u8 1 u8 the player forced u8 count, count x u32 NPC reference, f32 the screen's black
 * the fade goes to (big-endian); 11 + 4 x count bytes. OpenMW keeps the movement flags with the actors; the fade is
 * kept too, so a game saved dark loads dark until its script's FadeIn. */
static int forced_export(unsigned char *out,int capacity){   /* aw_forced_rules.c */
    uint32_t refs[FORCED];int i,n=0;
    for(i=0;i<FORCED;i++)if(forced_sneak[i])refs[n++]=forced_sneak[i];
    return AW_ForcedPack(out,capacity,aw_move_force_sneak,refs,n,V_ScreenFadeTarget());
}
static int forced_import(const unsigned char *p,int bytes){
    int player,n,k;float f;
    forced_reset();
    if((k=AW_ForcedUnpack(p,bytes,&player,forced_sneak,FORCED,&n,&f))<0){forced_reset();return -1;}
    forced_sneak_count();
    aw_move_force_sneak=player;V_ScreenFade(f,0);
    return k;
}
/* GetDetected's two sides: ACTOR as the one noticed (the player's sheet, else an actor that does not sneak: OpenMW sets
 * the sneak stance of an NPC only by ForceSneak, not carried; its Chameleon and Invisibility), an NPC as the observer */
static void detect_thief(edict_t *a,aw_crime_thief_t *t){
    eval_t *r;uint32_t ref;aw_actor_t *x;
    memset(t,0,sizeof(*t));t->fatigue_term=1;
    if(a==sv_player){crime_thief(t);return;}
    r=field_ref(a);ref=r && r->_float>0?(uint32_t)r->_float:0;
    if(!ref)return;
    t->sneaking=forced_find(ref)>=0;   /* a ForceSneak on the NPC (v0.0.62) */
    if((x=AW_ActorGet(ref,AW_ACTOR_NONE,0))!=NULL){
        t->fatigue_term=fatigue_term_of(x->dyn_cur[2],x->dyn_base[2]);
        if(x->reference)ref=x->reference;   /* the key the effects keep (as crime_witness reads Blind) */
    }
    t->chameleon=AW_EffectsMagnitude(ref,40,AW_EFFECT_NO_ARG);
    t->invisibility=AW_EffectsMagnitude(ref,39,AW_EFFECT_NO_ARG);
}
static int detect_observer(edict_t *o,aw_crime_witness_t *w){
    const aw_fighter_t *f;
    if(!o || o==sv_player || !crime_witness(o,w))return 0;    /* an NPC only */
    f=AW_CombatFighter(o);
    return w->can_report || (f && f->knocked && !f->dead);   /* awarenessCheck: alive (a knocked-down one still looks) */
}
/* OpenMW actors.cpp isActorDetected: an NPC observer, its own check; any other (a creature, no object): whether any NPC
 * within the actors' processing range (7168 original units) sees and notices ACTOR (creatures are not asked here) */
static int detected(edict_t *observer,edict_t *actor){
    aw_crime_thief_t t;aw_crime_witness_t w;int i;
    if(!actor || actor->free || !actor_like(actor))return 0;
    detect_thief(actor,&t);
    if(detect_observer(observer,&w))return AW_CrimeDetects(observer,&w.observer,actor,&t);
    for(i=1;i<sv.num_edicts;i++){
        edict_t *x=EDICT_NUM(i);vec3_t d;
        if(x==actor || x->free || strcmp(pr_strings+x->v.classname,"aw_npc"))continue;
        VectorSubtract(x->v.origin,actor->v.origin,d);
        if(Length(d)>7168*AW_MOVE_UNIT_SCALE || !detect_observer(x,&w))continue;
        if(AW_CrimeDetects(x,&w.observer,actor,&t))return 1;
    }
    return 0;
}
/* OnKnockout (OpenMW statsextensions.cpp OpOnKnockout, actors.cpp: the knocked-down flag holds for exactly one frame
 * when the knockdown starts): 1 in the frame a script first sees the actor's knockdown (a hit's or fatigue's) */
#define KNOCKS 16
static struct {int entity,map,knocked,frame;} knocks[KNOCKS];
static int knocked_now(edict_t *e){
    const aw_fighter_t *f=e?AW_CombatFighter(e):NULL;int i,n,slot=-1,down=f && f->knocked && !f->dead;
    if(!e)return 0;
    n=NUM_FOR_EDICT(e);
    for(i=0;i<KNOCKS;i++){
        if(knocks[i].entity==n && knocks[i].map==attached_map){slot=i;break;}
        if(slot<0 && (!knocks[i].knocked || knocks[i].map!=attached_map))slot=i;
    }
    if(!down){if(slot>=0 && knocks[slot].entity==n)knocks[slot].knocked=0;return 0;}
    if(slot<0)return 0;
    if(knocks[slot].entity!=n || knocks[slot].map!=attached_map || !knocks[slot].knocked){
        knocks[slot].entity=n;knocks[slot].map=attached_map;knocks[slot].knocked=1;knocks[slot].frame=host_framecount;
        knockouts++;
    }
    return knocks[slot].frame==host_framecount;
}
/* a point of the original's world (x y z) in this map's units, as Position converts it */
static void map_point(const float game[3],vec3_t local){
    int i;
    if(!AW_SourceToWorld(sv.name,(float *)game,local))for(i=0;i<3;i++)local[i]=game[i]/4.0f+room_shift[i];
}
static int small_call(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                      const unsigned char *strings,int nstrings,aw_mwcell_t *result){
    const char *axis=call_string(strings,nstrings,0);edict_t *e;
    switch(function){
    case AWF_GETANGLE:
        /* GetAngle AXIS (OpenMW OpGetAngle): the reference's rotation on the axis in degrees (aw_move_rules.c) */
        result->f=0;
        if(!axis)return AW_MWVM_CALL_READ;
        if(!(e=transform_entity(instance,target))){
            /* MWSCRIPT-ROTATE-NO-ENTITY-59: a mover placement reads the angle it stands at now, an object's angle (OpenMW's
             * object order, aw_move_rules.c AW_MoveScriptObjectAngle); before, 0 */
            float now[3];uint32_t ref=mover_reference(instance,target);
            if(ref && AW_MoverAngles(ref,now)){result->f=AW_MoveScriptObjectAngle(now,(unsigned char)axis[0]);transforms++;}
            else transforms_missed++;
            return AW_MWVM_CALL_READ;
        }
        result->f=AW_MoveScriptAngle(e==sv_player?sv_player->v.v_angle:e->v.angles,(unsigned char)axis[0],actor_like(e));
        return AW_MWVM_CALL_READ;
    case AWF_SETANGLE:{
        /* SetAngle AXIS DEGREES (OpenMW OpSetAngle, rotateObject): the reference turned to it; the player's view too */
        float q;int k;
        if(!axis || count<1)return 1;
        if(!(e=transform_entity(instance,target))){
            /* a scripted mover placement (WORLD-BUTTONS-62 part 2): its angle set, as an object's (not an actor's);
             * MWSCRIPT-ROTATE-NO-ENTITY-59: in OpenMW's object order (x minus the roll, y minus the pitch), and any
             * placement of the loaded room, adopted at its script's first call */
            if((k=AW_MoveScriptObjectAngleSet((unsigned char)axis[0],numbers[0].f,&q))>=0 &&
               AW_MoverSetAngle(mover_reference(instance,target),k,q)){mover_moves++;transforms++;}
            else transforms_missed++;
            return 1;
        }
        if((k=AW_MoveScriptAngleSet((unsigned char)axis[0],numbers[0].f,actor_like(e),&q))<0){transforms_missed++;return 1;}
        start_keep(e);
        if(e==sv_player){sv_player->v.v_angle[k]=q;VectorCopy(sv_player->v.v_angle,sv_player->v.angles);sv_player->v.fixangle=1;}
        else{e->v.angles[k]=q;SV_LinkEdict(e,false);pose_keep(e);}
        transforms++;return 1;}
    case AWF_MOVE:case AWF_MOVEWORLD:{
        /* Move / MoveWorld AXIS UNITS-A-SECOND (OpenMW OpMove: along the object's own axes; OpMoveWorld: the world's;
         * times the frame's duration; the actors standing on it go along) */
        vec3_t diff,f,r,u;float step=count>=1?numbers[0].f*(float)host_frametime*AW_MOVE_UNIT_SCALE:0;
        if(!axis)return 1;
        if(!(e=transform_entity(instance,target))){
            /* no entity: a scripted mover the CHIM world draws as a placement (the Ghostgate portcullises) moves
             * along the world's axes; MWSCRIPT-ROTATE-NO-ENTITY-59: Move along its own axes (OpenMW: its attitude x
             * the axis; AngleVectors of the angles it stands at: a placement's model axes), any placement of the
             * loaded room adopted at its script's first call, and the actors standing on it carried along */
            int k=tolower((unsigned char)axis[0])-'x';uint32_t ref=mover_reference(instance,target);
            diff[0]=diff[1]=diff[2]=0;
            if(ref && function==AWF_MOVEWORLD && k>=0 && k<=2)diff[k]=step;
            else if(ref && function==AWF_MOVE){
                float now[3];
                if(!AW_MoverAngles(ref,now)){transforms_missed++;return 1;}   /* not loaded: no angles to move along */
                AngleVectors(now,f,r,u);
                if(!AW_MoveScriptLocal(f,r,u,(unsigned char)axis[0],step,diff)){transforms_missed++;return 1;}
            }else{transforms_missed++;return 1;}
            if(diff[0] || diff[1] || diff[2])carry_standing(ref,diff);
            if(AW_MoverShift(ref,diff)){mover_moves++;transforms++;return 1;}
            transforms_missed++;return 1;
        }
        if(function==AWF_MOVE){
            AngleVectors(e->v.angles,f,r,u);
            if(!AW_MoveScriptLocal(f,r,u,(unsigned char)axis[0],step,diff)){transforms_missed++;return 1;}
        }else{
            int k=tolower((unsigned char)axis[0])-'x';
            if(k<0 || k>2){transforms_missed++;return 1;}
            diff[0]=diff[1]=diff[2]=0;diff[k]=step;
        }
        move_by(e,diff);return 1;}
    case AWF_SETPOS:{
        /* SetPos AXIS VALUE (OpenMW OpSetPos): the reference's position on the axis, the original's units */
        float game[3];vec3_t local;int k;
        if(!axis || count<1)return 1;
        k=tolower((unsigned char)axis[0])-'x';
        if(!(e=transform_entity(instance,target))){
            /* SETPOS-MOVER-NO-ENTITY-68 (v0.0.68): a scripted mover the CHIM world draws as a placement without an
             * entity (the floating crates of Old Mournhold's Forgotten Sewer, script floatAboveStartHeight) moves to
             * the value on that axis: from where it stands now (AW_MoverOrigin, map units) by the difference, the
             * other axes kept (AW_MoverShift); before, SetPos needed an entity and the crates never floated */
            vec3_t now;uint32_t ref=mover_reference(instance,target);   /* MWSCRIPT-ROTATE-NO-ENTITY-59: any room placement */
            if(k>=0 && k<=2 && AW_MoverOrigin(ref,now)){
                to_game_units(now,game);game[k]=numbers[0].f;map_point(game,local);
                if(AW_MoverSetAxis(ref,k,local[k])){mover_moves++;transforms++;return 1;}
            }
            transforms_missed++;return 1;
        }
        if(k<0 || k>2){transforms_missed++;return 1;}
        start_keep(e);
        to_game_units(e->v.origin,game);game[k]=numbers[0].f;map_point(game,local);
        VectorSubtract(local,e->v.origin,local);local[(k+1)%3]=local[(k+2)%3]=0;   /* only that axis moves */
        VectorAdd(e->v.origin,local,e->v.origin);SV_LinkEdict(e,false);transforms++;pose_keep(e);
        return 1;}
    case AWF_SETATSTART:{
        int i;
        if(!(e=transform_entity(instance,target))){
            /* a scripted mover placement back where the game data put it (WORLD-BUTTONS-62; MWSCRIPT-ROTATE-NO-ENTITY-59:
             * any room placement, adopted, which marks one its script sets back now and then) */
            if(AW_MoverAtStart(mover_reference(instance,target))){mover_moves++;transforms++;}
            else transforms_missed++;
            return 1;
        }
        if((i=start_find(e))>=0){
            VectorCopy(starts[i].origin,e->v.origin);VectorCopy(starts[i].angles,e->v.angles);SV_LinkEdict(e,false);
            pose_restart(e);   /* WORLD-OBJECT-STATE-NOT-SAVED-59: the kept place goes with it */
        }   /* never moved by a script on this map: it stands where it started */
        transforms++;return 1;}
    case AWF_FACE:{
        /* Face X Y (OpenMW aiextensions.cpp OpFace, aiface.cpp: an actor, not the player, turns to face the point; the
         * original turns it at its turning speed, here at once); Q_atan2: no atan the 68040 lacks */
        float game[3];vec3_t local;
        if(count<2 || !(e=transform_target(instance,target)))return 1;
        if(e==sv_player || !is_actor(e)){transforms_missed++;return 1;}
        to_game_units(e->v.origin,game);game[0]=numbers[0].f;game[1]=numbers[1].f;map_point(game,local);
        if(local[0]!=e->v.origin[0] || local[1]!=e->v.origin[1])
            e->v.angles[1]=(float)(Q_atan2(local[1]-e->v.origin[1],local[0]-e->v.origin[0])*180/M_PI);
        transforms++;return 1;}
    case AWF_GETDETECTED:{
        /* GetDetected ACTOR (OpenMW aiextensions.cpp OpGetDetected): see detected() above */
        vec3_t at;int n=locate(instance,target,at);
        result->i=detected(n>0?edict_of(n):NULL,named_actor(axis));
        detections++;if(result->i)detections_yes++;
        return AW_MWVM_CALL_READ;}
    case AWF_GETLOS:case AWF_GETLINEOFSIGHT:{
        /* GetLOS ACTOR (OpenMW OpGetLineOfSight, World::getLOS): both actors, enabled, eye to eye through the world */
        vec3_t at;int n=locate(instance,target,at);edict_t *t=named_actor(axis);
        e=n>0?edict_of(n):NULL;
        result->i=e && t && actor_like(e) && actor_like(t) && AW_CrimeSight(e,t);
        sightings++;return AW_MWVM_CALL_READ;}
    case AWF_GETINTERIOR:
        /* GetInterior (OpenMW cellextensions.cpp OpGetInterior): 1 while the player is in an interior (a room map) */
        result->i=map_room!=0;return AW_MWVM_CALL_READ;
    case AWF_GETCURRENTWEATHER:
        result->i=AW_WeatherCurrent();return AW_MWVM_CALL_READ;
    case AWF_CHANGEWEATHER:
        /* ChangeWeather REGION WEATHER (OpenMW skyextensions.cpp OpChangeWeather, weather.cpp changeWeather): the
         * compiler hands the region's catalogue index first; aw_weather.c keeps it until the region's next change */
        if(count<2 || !AW_WeatherChangeByScript(numbers[0].i,numbers[1].i)){weather_refused++;return 1;}
        weather_calls++;AW_MwvmStateChanged();return 1;
    case AWF_MODREGION:{
        /* ModRegion REGION CHANCES... (OpenMW OpModRegion, weather.cpp modRegion: the first chances replaced, kept for
         * the game and saved) */
        int chances[AW_WEATHERS],k,n=count-1;
        if(n>AW_WEATHERS)n=AW_WEATHERS;
        for(k=0;k<n;k++)chances[k]=numbers[1+k].i;
        if(count<1 || !AW_WeatherModRegionByScript(numbers[0].i,chances,n<0?0:n)){weather_refused++;return 1;}
        weather_calls++;AW_MwvmStateChanged();return 1;}
    case AWF_ONKNOCKOUT:{
        vec3_t at;int n=locate(instance,target,at);e=n>0?edict_of(n):NULL;
        result->i=e && e!=sv_player && knocked_now(e);return AW_MWVM_CALL_READ;}
    case AWF_WAKEUPPC:{
        /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the script that woke the player, named on the rest's end line */
        char who[96];who[0]=0;
        if(AW_RestWatching())script_who(instance,who,sizeof(who));
        if(AW_RestWakeBy(who)){wakeups++;AW_MwvmStateChanged();}
        return 1;}
    case AWF_ROTATEWORLD:{
        /* RotateWorld AXIS DEGREES-A-SECOND (OpenMW OpRotateWorld: about the world's axis, times the frame's duration;
         * an actor only about z). About z that is Rotate's turn; about x and y it is taken as Quake's pitch and roll,
         * exact for an object standing upright (the game's one use turns a door about z) */
        float step=count>=1?numbers[0].f*(float)host_frametime:0;int k;
        if(!axis)return 1;
        if(!(e=transform_entity(instance,target))){
            /* a scripted mover placement (the Shishi skull, RotateWorld z): about z exact (Quake's yaw is the outermost
             * turn); about x and y taken as its own axes (MWSCRIPT-ROTATE-NO-ENTITY-59, aw_move_rules.c: roll and pitch),
             * exact for a placement not turned about z; any room placement, adopted at its script's first call */
            float d[3]={0,0,0};
            if(AW_MoveScriptObjectTurn((unsigned char)axis[0],step,d) &&
               AW_MoverTurn(mover_reference(instance,target),d)){mover_moves++;transforms++;}
            else transforms_missed++;
            return 1;
        }
        k=tolower((unsigned char)axis[0]);
        if(k!='z' && ((k!='x' && k!='y') || actor_like(e))){transforms_missed++;return 1;}
        start_keep(e);
        if(k=='z')e->v.angles[1]-=step;else if(k=='x')e->v.angles[0]+=step;else e->v.angles[2]+=step;
        SV_LinkEdict(e,false);transforms++;pose_keep(e);return 1;}
    case AWF_GETPCSNEAKING:
        /* GetPCSneaking (OpenMW controlextensions.cpp OpGetPcSneaking, isSneaking): the player sneaks (aw_move.c) */
        result->i=AW_MoveSneaking();return AW_MWVM_CALL_READ;
    case AWF_GETWEAPONDRAWN:{
        /* GetWeaponDrawn (OpenMW miscextensions.cpp OpGetWeaponDrawn: the draw state is the weapon and it shows): the
         * player's readied hands without a torch (the disposition's rule); an actor while it fights (the combat layer
         * readies its weapon for the fight) */
        vec3_t at;int n=locate(instance,target,at);const aw_fighter_t *f;
        e=n>0?edict_of(n):NULL;
        if(e==sv_player || target==AW_MWVM_PLAYER)result->i=disposition_weapon_drawn();
        else result->i=e && (f=AW_CombatFighter(e))!=NULL && !f->dead;
        return AW_MWVM_CALL_READ;}
    case AWF_SETDELETE:
        /* SetDelete 1 / 0 (OpenMW miscextensions.cpp OpSetDelete: the reference deleted from the world, or back); any
         * other number does nothing (OpenMW: an error). With the world change list (the default) it is a delete, not a
         * Disable: count 0, its script stops (object_set_deleted); without it, the older object state's Disable */
        if(count<1 || (numbers[0].i!=0 && numbers[0].i!=1))return 1;
        /* MWSCRIPT-SETDELETE-STOPS-66: deleted for good with the world change list (object_set_deleted); the old
         * object table keeps the earlier Disable / Enable */
        if(aw_ledger_on){uint32_t ref=target_reference(instance,target);
            if(ref && ref<=AW_LEDGER_ID)object_set_deleted(ref,numbers[0].i);}
        else host_object(instance,target,numbers[0].i?AWM_DISABLE:AWM_ENABLE,0);
        AW_MwvmStateChanged();transforms++;
        return 1;
    }
    return 0;
}
/* GetResist* / SetResist* / ModResist* (v0.0.62, MWSCRIPT-GAP-FUNCTIONS-62; OpenMW 0.51 statsextensions.cpp
 * OpGetMagicEffect, OpSetMagicEffect, OpModMagicEffect): the value is the resistance's magnitude less its weakness's,
 * the elemental shield added for fire, frost and shock; Set moves the actor's base modifier by the difference to the
 * new value, Mod by the number (aw_effects.c AW_EffectsBaseModify, kept in saved games with the effects) */
static const struct {int get,set,mod,effect,weakness,shield;} resists[]={
    {AWF_GETRESISTFIRE,AWF_SETRESISTFIRE,AWF_MODRESISTFIRE,90,28,4},
    {AWF_GETRESISTFROST,AWF_SETRESISTFROST,AWF_MODRESISTFROST,91,29,6},
    {AWF_GETRESISTSHOCK,AWF_SETRESISTSHOCK,AWF_MODRESISTSHOCK,92,30,5},
    {AWF_GETRESISTMAGICKA,AWF_SETRESISTMAGICKA,AWF_MODRESISTMAGICKA,93,31,-1},
    {AWF_GETRESISTDISEASE,AWF_SETRESISTDISEASE,AWF_MODRESISTDISEASE,94,32,-1},
    {AWF_GETRESISTBLIGHT,AWF_SETRESISTBLIGHT,AWF_MODRESISTBLIGHT,95,33,-1},
    {AWF_GETRESISTCORPRUS,AWF_SETRESISTCORPRUS,AWF_MODRESISTCORPRUS,96,34,-1},
    {AWF_GETRESISTPOISON,AWF_SETRESISTPOISON,AWF_MODRESISTPOISON,97,35,-1},
    {AWF_GETRESISTNORMALWEAPONS,AWF_SETRESISTNORMALWEAPONS,AWF_MODRESISTNORMALWEAPONS,98,36,-1},
    {AWF_GETRESISTPARALYSIS,AWF_SETRESISTPARALYSIS,AWF_MODRESISTPARALYSIS,99,-1,-1},
    /* v0.0.63 (UNDERWATER-BREATH-62): Get/Set/ModWaterBreathing, the same calls on Water Breathing; the read also
     * counts the always-active spells of the actor's list (the Argonians' ability), as OpenMW's magic effects do */
    {AWF_GETWATERBREATHING,AWF_SETWATERBREATHING,AWF_MODWATERBREATHING,AW_EFFECT_WATER_BREATHING,-1,-1},
    /* v0.0.63 (MWSCRIPT-GAPS-63, the functions no game script calls: the console's): the other magic effects of the
     * script family, by OpenMW 0.51 statsextensions.cpp's table (OpGetMagicEffect / OpSetMagicEffect /
     * OpModMagicEffect): Chameleon, Water Walking, Swift Swim (SwimSpeed), Jump (SuperJump), Levitate (Flying), Shield
     * (ArmorBonus), Sound (CastPenalty), Silence, Blind, Paralyze, Invisibility, Fortify Attack (AttackBonus),
     * Sanctuary (DefendBonus); no weakness, no shield; the read counts the always-active spells as Water Breathing's */
    {AWF_GETCHAMELEON,AWF_SETCHAMELEON,AWF_MODCHAMELEON,40,-1,-1},
    {AWF_GETWATERWALKING,AWF_SETWATERWALKING,AWF_MODWATERWALKING,2,-1,-1},
    {AWF_GETSWIMSPEED,AWF_SETSWIMSPEED,AWF_MODSWIMSPEED,1,-1,-1},
    {AWF_GETSUPERJUMP,AWF_SETSUPERJUMP,AWF_MODSUPERJUMP,9,-1,-1},
    {AWF_GETFLYING,AWF_SETFLYING,AWF_MODFLYING,10,-1,-1},
    {AWF_GETARMORBONUS,AWF_SETARMORBONUS,AWF_MODARMORBONUS,3,-1,-1},
    {AWF_GETCASTPENALTY,AWF_SETCASTPENALTY,AWF_MODCASTPENALTY,48,-1,-1},
    {AWF_GETSILENCE,AWF_SETSILENCE,AWF_MODSILENCE,46,-1,-1},
    {AWF_GETBLINDNESS,AWF_SETBLINDNESS,AWF_MODBLINDNESS,AW_EFFECT_BLIND,-1,-1},
    {AWF_GETPARALYSIS,AWF_SETPARALYSIS,AWF_MODPARALYSIS,45,-1,-1},
    {AWF_GETINVISIBLE,AWF_SETINVISIBLE,AWF_MODINVISIBLE,39,-1,-1},
    {AWF_GETATTACKBONUS,AWF_SETATTACKBONUS,AWF_MODATTACKBONUS,AW_EFFECT_FORTIFY_ATTACK,-1,-1},
    {AWF_GETDEFENDBONUS,AWF_SETDEFENDBONUS,AWF_MODDEFENDBONUS,AW_EFFECT_SANCTUARY,-1,-1}};
#define RESIST_PASSIVE_FIRST 10   /* Water Breathing's row and the rows after it count the always-active spells */
static unsigned long resist_calls,resist_refused,fades;
static float resist_value(uint32_t owner,int k){
    float v=AW_EffectsMagnitude(owner,resists[k].effect,AW_EFFECT_NO_ARG);
    if(resists[k].weakness>=0)v-=AW_EffectsMagnitude(owner,resists[k].weakness,AW_EFFECT_NO_ARG);
    if(resists[k].shield>=0)v+=AW_EffectsMagnitude(owner,resists[k].shield,AW_EFFECT_NO_ARG);
    return v;
}
/* HasSoulGem / RemoveSoulGem CREATURE [COUNT] (v0.0.62; OpenMW 0.51 miscextensions.cpp OpHasSoulGem, OpRemoveSoulGem):
 * the player's filled soul gems whose soul is that creature (aw_actorstate.c AW_Gem*: the soul as its ACTB row); Remove
 * takes COUNT of them (1 when not given), each gem item leaving the inventory with its soul, as OpenMW removes the
 * item (Azura's Star too). Another actor carries no filled gems here: 0, nothing. */
static unsigned long gem_calls,hurts,drops;
static int soul_gems(int function,int target,const char *creature,int count){
    int row,i,n=0;char gem[40];int soul;
    if(target!=AW_MWVM_PLAYER || !creature || !AW_MwscriptActors() || (row=AW_ActorFind(creature))<0)return 0;
    gem_calls++;
    for(i=AW_GemCount()-1;i>=0;i--){
        if(!AW_GemAt(i,gem,sizeof(gem),&soul) || soul!=row)continue;
        if(function==AWF_HASSOULGEM){n++;continue;}
        if(n>=count)break;
        AW_TX_CAUSE(("a script's RemoveSoulGem %s",creature));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        AW_GemRemove(i);AW_ItemAdd(&aw_state,gem,-1);n++;
        AW_TX_CAUSE_END();
    }
    if(function==AWF_REMOVESOULGEM && n)AW_MwvmStateChanged();
    return n;
}
/* --- OnPCEquip and PCSkipEquip (v0.0.62, MWSCRIPT-GAP-FUNCTIONS-62; OpenMW 0.51 mwgui/inventorywindow.cpp useItem).
 * The compiler's EQUP rows name the carried items whose script declares OnPCEquip or PCSkipEquip, with the slots of
 * those locals. When the player equips one (the inventory window, aw_worldui.c): its script's PCSkipEquip 1 = the
 * script takes the equipping: OnPCEquip is set to 1 and nothing is worn; else OnPCEquip 0, the item is worn, then
 * OnPCEquip 1. The item's script then runs while the item is carried (OpenMW runs the scripts of the player's items),
 * as an instance of its own key (CARRIED_KEY and the item id's hash) that follows the player, its values parked on a
 * map change and saved with every object's; it reads OnPCEquip, shows its message box (with its buttons; the choice
 * read by GetButtonPressed) and resets it, as in the original. A save keeps its values by the item (the name hash of
 * its id, SAVE-ITEM-SCRIPT-LOCALS-66), and a load runs the script again of every carried item whose values it brought.
 * SAVE-ITEM-SCRIPT-LOCALS-66: the key was 0xFE000000 | hash, which has bit 30, the held items' bit (aw_mwcode.h
 * AWB_HELD_BIT): the interpreter took it for a held item's and dropped its values at every map change, and the save
 * skipped them. Now bits 24-29 all set and bit 30 clear: neither a placed reference's key nor a held item's. */
#define CARRIED_ITEMS 16
#define CARRIED_KEY 0x3F000000u
#define CARRIED_REF(r) (((r)&0xFF000000u)==CARRIED_KEY)
typedef struct {int script,on,skip;} equip_row_t;
static struct {uint32_t key;char id[64];int script;} carried_items[CARRIED_ITEMS];
static unsigned long equip_reactions,equip_skipped,carried_refused;
/* the low 24 bits of the id's name hash (aw_ledger.h AW_LedgerNameHash; tools/mwscript/awms.py refuses two worn items'
 * ids that share them), never 0 */
static uint32_t carried_key(const char *id){
    uint32_t h=AW_LedgerNameHash(id)&0xFFFFFFu;
    return CARRIED_KEY|(h?h:1u);
}
/* SAVE-ITEM-SCRIPT-LOCALS-66: the item behind each carried key met this session (CARRIED_KEY | low bits -> the full
 * name hash of its id), so a save names the item of values parked after it left the inventory; one entry per worn
 * item kind with a script (the game: 40), grown from the heap; emptied with the carried items */
#define CARRIED_NAMES_MAX 256
AW_RESIDENT_GROWS("worn items' ids met, for the save (SAVE-ITEM-SCRIPT-LOCALS-66)",CARRIED_NAMES_MAX,8);
static struct carried_name_s {uint32_t key,item;} *carried_names;static int carried_name_count,carried_name_capacity;
static int carried_name_add(uint32_t key,uint32_t item){
    int i;
    for(i=0;i<carried_name_count;i++)if(carried_names[i].key==key){carried_names[i].item=item;return 1;}
    if(carried_name_count>=CARRIED_NAMES_MAX)return 0;
    if(carried_name_count==carried_name_capacity){
        int want=carried_name_capacity?carried_name_capacity*2:16;struct carried_name_s *grown;
        if(!(grown=(struct carried_name_s *)AW_TryRealloc(carried_names,(unsigned long)want*sizeof(*grown))))return 0;
        carried_names=grown;carried_name_capacity=want;
    }
    carried_names[carried_name_count].key=key;carried_names[carried_name_count].item=item;carried_name_count++;
    return 1;
}
static uint32_t carried_name_of(uint32_t key){
    int i;for(i=0;i<carried_name_count;i++)if(carried_names[i].key==key)return carried_names[i].item;
    return 0;
}
static int equip_row(const char *id,equip_row_t *out){
    uint32_t off,rows,bytes,i;char name[64];
    if(!resident || !id || !AW_MwvmSection("EQUP",&off,&rows,&bytes) || off+bytes>resident_bytes || 8ul*rows>bytes)
        return 0;
    for(i=0;i<rows;i++){
        const unsigned char *r=resident+off+8*i;
        if(!read_string((r[0]<<8)|r[1],name,sizeof(name)) || !same_id(name,id))continue;
        out->script=(r[2]<<8)|r[3];out->on=r[4]==0xFF?-1:r[4];out->skip=r[5]==0xFF?-1:r[5];
        return 1;
    }
    return 0;
}
static int instance_of_reference(uint32_t key){
    int i,n=AW_MwvmInstanceCount();
    for(i=0;i<n;i++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(i);
        if(in && (in->flags&AWI_USED) && in->reference==key)return i;
    }
    return -1;
}
static void carried_add(const char *id,int script){
    uint32_t key=carried_key(id);int i,slot=-1;
    if(!carried_name_add(key,AW_LedgerNameHash(id)))carried_refused++;   /* a save then refuses (locals_put) */
    for(i=0;i<CARRIED_ITEMS;i++){
        if(carried_items[i].key==key)return;
        if(slot<0 && !carried_items[i].key)slot=i;
    }
    if(slot<0){carried_refused++;return;}
    carried_items[slot].key=key;carried_items[slot].script=script;
    Q_snprintf(carried_items[slot].id,sizeof(carried_items[slot].id),"%s",id);
}
/* ITEM-SCRIPT-RUNS-TWICE-72: an item with a row here runs its script as its own instance, never also as the script's
 * carried run (aw_mwvm.c AW_MwvmPcAdd: the script's global instance, with values of its own). OpenMW 0.51 runs one
 * instance per item and sets OnPCEquip on that item's own locals (mwgui/inventorywindow.cpp useItem,
 * mwworld/inventorystore.cpp unequipSlot). Before, the item's gain and every map change (carried_sync runs before
 * carried_tick attaches the rows again) started the carried run beside the worn item's own: Wraithguard's script wrote
 * wraithguardEquipped 1 from its own instance and 0 from the carried run (OnPCEquip 0 there), whichever ran last, and
 * Keening hurt its bearer in Akulakhan's Chamber with Wraithguard worn (v0.0.72-dev7). 1 when item ID has a row. */
static int carried_owns(const char *id){
    uint32_t key=carried_key(id);int i;
    for(i=0;i<CARRIED_ITEMS;i++)if(carried_items[i].key==key)return 1;
    return 0;
}
/* a gain of the item whose id hashes to HASH (the PADD rows' text hash) of a kind with a row here running SCRIPT: its
 * OnPCAdd (SLOT; AW_MWVM_NO_SLOT: none) is set on that instance and no carried run starts. 1 taken. */
static int carried_own_gain(uint32_t hash,int script,int slot){
    int i;
    for(i=0;i<CARRIED_ITEMS;i++){
        const char *id=carried_items[i].id;
        if(!carried_items[i].key || carried_items[i].script!=script)continue;
        if(AW_MwvmTextHash(id,(int)strlen(id))!=hash)continue;
        if(slot!=AW_MWVM_NO_SLOT && AW_MwvmLocalSet(carried_items[i].key,script,slot,1))AW_MwvmStateChanged();
        return 1;
    }
    return 0;
}
/* 1 when a carried item without a row here names SCRIPT: the script's carried run is that item's */
static int carried_unowned(int script){
    int i,s,slot;
    for(i=0;i<aw_state.items.count;i++){
        const char *id;
        if(AW_ITEM_ROW(&aw_state,i)->value<=0)continue;
        id=AW_ITEM_ID(&aw_state,i);
        if(AW_MwvmPcAddRow(AW_MwvmTextHash(id,(int)strlen(id)),&s,&slot) && s==script && !carried_owns(id))return 1;
    }
    return 0;
}
/* after the frame's gains and removals, before the scripts run: the carried run of a script whose carried items all
 * run their own attached instances stops (its values stay); looked at only after a row's attach (a map change, a
 * load, an equipping) or a carried run's start, never every frame */
static unsigned long carried_doubles,carried_runs_seen;static int carried_recheck;
static void carried_single(void){
    int i,s;
    if(!carried_recheck && carried_runs_seen==carried_started+pcadd_carried)return;
    carried_recheck=0;carried_runs_seen=carried_started+pcadd_carried;
    for(i=0;i<CARRIED_ITEMS;i++){
        if(!carried_items[i].key)continue;
        s=carried_items[i].script;
        if(!AW_MwvmScriptRunning(s) || instance_of_reference(carried_items[i].key)<0 || carried_unowned(s))continue;
        if(AW_MwvmCarriedStop(s))carried_doubles++;
    }
}
/* every frame before the scripts run: each carried item's script attached (again after a map change) at the
 * player; one no longer carried leaves (its values parked) */
static void carried_tick(const float player[3]){
    int i,k;
    for(i=0;i<CARRIED_ITEMS;i++){
        if(!carried_items[i].key)continue;
        if(AW_StateGet(&aw_state,AW_ITEM,carried_items[i].id)<=0){AW_MwvmDetach(carried_items[i].key);carried_items[i].key=0;continue;}
        if((k=instance_of_reference(carried_items[i].key))<0){
            if((k=AW_MwvmAttach(carried_items[i].key,carried_items[i].script,0,-1,player))<0){carried_refused++;continue;}
            carried_recheck=1;   /* ITEM-SCRIPT-RUNS-TWICE-72: its script's carried run is looked at (carried_single) */
        }
        AW_MwvmSetOrigin(k,player);
    }
}
static void carried_reset(void){memset(carried_items,0,sizeof(carried_items));carried_name_count=0;}
/* SCRIPTED-ITEMS-IN-PLAY-70 (AW_EQUIP_SCRIPT_BOOK): a book or scroll used from the inventory window, before it is read
 * or cast. OpenMW 0.53 mwgui/inventorywindow.cpp useItem 612-653: the item's PCSkipEquip 1 = its script takes the use
 * (OnPCEquip 1, nothing read: the sealed papers ask about their seal, the Scroll of the Wolf Ender cures a werewolf);
 * else OnPCEquip 0, and for a book PCSkipEquip 1 (a book's OnPCEquip is never set by its use), then ActionRead. Before,
 * the window read every book at once and its script was never asked (BOOK-USE-SKIPS-SCRIPT-70). The values are the
 * item's own: its kind's carried instance when one runs or was parked (an item used this way before), else its
 * script's carried run, the instance a carried book runs as from its arrival (aw_mwvm.c AW_MwvmPcAdd), so the
 * PCSkipEquip its script set there is the one read; with neither, its kind's own from now on. */
static unsigned long books_used,books_taken;
static void book_local(int own,uint32_t key,const equip_row_t *r,int slot,uint32_t bits){
    if(slot<0)return;
    if(own==2)AW_MwvmCarriedLocal(r->script,slot,NULL,1,bits);else AW_MwvmLocalSet(key,r->script,slot,bits);
}
static int book_use(const aw_inventory_item_t *it,const equip_row_t *r){
    uint32_t key=carried_key(it->id);aw_mwcell_t v;int s,own,probe=r->skip>=0?r->skip:r->on;
    v.i=0;
    own=AW_MwvmLocalGet(key,probe,&s,&v) && s==r->script?1:AW_MwvmCarriedLocal(r->script,probe,&v,0,0)?2:0;
    if(!own){carried_add(it->id,r->script);own=1;v.i=0;}
    books_used++;
    if(r->skip>=0 && v.i==1){
        book_local(own,key,r,r->on,1);books_taken++;AW_MwvmStateChanged();return 1;
    }
    book_local(own,key,r,r->on,0);book_local(own,key,r,r->skip,1);AW_MwvmStateChanged();
    return 0;
}
/* the inventory window's Equip: PHASE 0 before (1: the script takes it, nothing is worn), 1 after it was worn */
static int equip_script(const aw_inventory_item_t *it,int phase){
    equip_row_t r;uint32_t key;
    if(!it || !it->script[0] || !equip_row(it->id,&r))return 0;
    if(phase==AW_EQUIP_SCRIPT_BOOK)return book_use(it,&r);
    key=carried_key(it->id);carried_add(it->id,r.script);
    /* PHASE 2, taken off (OpenMW 0.51 InventoryStore::unequipSlot): OnPCEquip 0, so a script that acts while its
     * item is worn (ouch_sunder, MWSCRIPT-UNPLACED-RECORD-SCRIPTS-61) stops acting */
    if(phase==2){if(r.on>=0){AW_MwvmLocalSet(key,r.script,r.on,0);AW_MwvmStateChanged();}return 0;}
    if(phase==0){
        aw_mwcell_t v;int s;
        if(r.skip>=0 && AW_MwvmLocalGet(key,r.skip,&s,&v) && s==r.script && v.i==1){
            if(r.on>=0)AW_MwvmLocalSet(key,r.script,r.on,1);
            equip_skipped++;AW_MwvmStateChanged();return 1;
        }
        if(r.on>=0)AW_MwvmLocalSet(key,r.script,r.on,0);
        return 0;
    }
    if(r.on>=0){AW_MwvmLocalSet(key,r.script,r.on,1);equip_reactions++;AW_MwvmStateChanged();}
    return 0;
}
/* SCRIPTED-ITEMS-IN-PLAY-70 (aw_inventory.c slot_clear, the rings' turn and the drops: aw_inventory_slot_left): item ID
 * left an equipment slot of the player's with its copies still carried, whatever took it off: another cuirass into the
 * cuirass slot, a two-handed weapon taking the shield, the rings' turn, Unequip, a drop. Its script's OnPCEquip reads 0
 * from its next run (OpenMW 0.53 mwworld/inventorystore.cpp unequipSlot, which mwworld/actionequip.cpp, the window's
 * drop and transfer and OpDrop all go through): the uniforms' WearingLegionUni and WearingOrdinatorUni go back to 0,
 * Sunder and the Darksun Shield stop hurting their wrong bearer, the teleport amulets ask again when next worn. Before,
 * only the window's own Unequip did it, so a uniform swapped for another cuirass kept the global at 1. The values are
 * the ones its equipping set (its kind's carried instance, or its parked values); an item no equipping of this session
 * touched has nothing to change. */
static unsigned long slot_left_resets;
static void slot_left(aw_state_t *s,const char *id){
    equip_row_t r;aw_mwcell_t v;int script;uint32_t key;
    if(s!=&aw_state || !id || !id[0] || !equip_row(id,&r) || r.on<0)return;
    key=carried_key(id);
    if(!AW_MwvmLocalGet(key,r.on,&script,&v) || script!=r.script || !v.i)return;
    AW_MwvmLocalSet(key,r.script,r.on,0);slot_left_resets++;AW_MwvmStateChanged();
}
/* Resurrect (v0.0.62; OpenMW 0.51 statsextensions.cpp OpResurrect: an actor other than the player is reset to its game
 * data, "as per original engine behavior": alive, its stats, inventory and place the data's). Its change row, live
 * record and body contents go (aw_actors.c AW_ActorsReset), the entity is spawned again from its map's entity block
 * (its data place), or, outdoors where the actor table spawns it, from its record's base text where it stands, its
 * script kept with its values. The player is not resurrected here (his death has its own screen): nothing. */
static unsigned long resurrections,resurrect_refused;
static int resurrect(int instance,int target){
    vec3_t at,origin;int n=locate(instance,target,at),i,script=-1;edict_t *e=n>0?edict_of(n):NULL,*x;uint32_t ref;
    const char *ents,*block=NULL;char *own=NULL,*text=NULL,id[64],tail[40];unsigned long len=0;float yaw;eval_t *v;
    if(target==AW_MWVM_PLAYER || !e || e->free || e==sv_player || !is_actor(e) || !(ref=ref_of_edict(e))){
        resurrect_refused++;return 1;}
    VectorCopy(e->v.origin,origin);yaw=e->v.angles[1];id[0]=0;
    if((v=field_source(e))!=NULL && v->string){
        strncpy(id,pr_strings+v->string,sizeof(id)-1);id[sizeof(id)-1]=0;}
    ents=sv.worldmodel?sv.worldmodel->entities:NULL;
    if(ents)block=AW_MwvmEntityBlock(ents,(unsigned long)strlen(ents),ref,&len);
    if(!block && id[0] && (own=AW_ActorsBaseText(id,&len))!=NULL && len>=2 && own[len-1]=='}'){
        int t=sprintf(tail,"\n\"aw_ref\" \"%lu\"\n}",(unsigned long)ref);
        if((text=(char *)AW_TryMalloc(len+(unsigned long)t+1))!=NULL){
            memcpy(text,own,len-1);memcpy(text+len-1,tail,(size_t)t+1);len=len-1+(unsigned long)t;block=text;}
    }
    if(!block){free(own);resurrect_refused++;return 1;}
    for(i=0;i<AW_MwvmInstanceCount();i++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(i);
        if(in && in->reference==ref){script=in->script;break;}
    }
    AW_ActorsReset(ref);
    if(text)AW_ActorsArriveHere(ref,origin,yaw);      /* outdoors from the base text: where it lay */
    AW_ActorsRemove(e);
    x=AW_ActorsSpawnVisitor(block,len);
    free(own);free(text);
    edict_refs_refresh();
    if(x && script>=0){
        AW_MwvmDetach(ref);
        if(AW_MwvmAttach(ref,script,map_room?AWB_INTERIOR:0,NUM_FOR_EDICT(x),x->v.origin)>=0)attach_edicts++;
        else attach_refused++;
    }
    if(x)resurrections++;else resurrect_refused++;
    AW_MwvmStateChanged();
    return 1;
}
/* HitOnMe WEAPON (MWSCRIPT-INVENTORY-HITONME-62; OpenMW 0.51 miscextensions.cpp OpHitOnMe: 1 when the actor's last hit
 * object is that weapon id, and then it is cleared; Creature/Npc::onHit keeps the weapon of every successful blow, the
 * heart's LorkhanHeart waits for Keening and Sunder). The player's right-hand weapon id is kept per victim reference by
 * the combat's hook (aw_combat.c AW_CombatLastHit*, 8 rows); an NPC's or a creature's weapon has no record id in
 * its sheet yet, so a blow on the player is counted, not kept. */
static unsigned long hits_kept,hits_npc,hits_read,hits_matched;
static unsigned long id_hash(const char *s){
    unsigned long h=2166136261UL;
    for(;s && *s;s++)h=((h^(unsigned long)(unsigned char)tolower((unsigned char)*s))*16777619UL)&0xffffffffUL;
    return h;
}
static void weapon_hit(edict_t *attacker,edict_t *victim){
    const char *id;uint32_t ref;
    if(!attacker || !victim)return;
    if(attacker!=sv_player){hits_npc++;return;}
    id=aw_state.inventory.equipped[AW_SLOT_RIGHT];
    if(!id[0] || !(ref=ref_of_edict(victim)))return;
    AW_CombatLastHitSet(ref,id_hash(id));hits_kept++;
}
static int hit_on_me(int instance,int target,const char *weapon){
    vec3_t at;int n;uint32_t ref;
    hits_read++;
    if(!weapon || !*weapon || target==AW_MWVM_PLAYER)return 0;
    n=locate(instance,target,at);
    ref=n>0?ref_of_edict(edict_of(n)):0;
    if(!ref)ref=target_reference(instance,target);
    if(!AW_CombatLastHitTake(ref,id_hash(weapon)))return 0;
    hits_matched++;return 1;
}
/* v0.0.63 (MWSCRIPT-GAPS-63): functions no game script of the three masters calls, carried out for the console and
 * for add-on content. Every one is a read or a view switch; nothing resident is added (a few counters). */
static unsigned long uncalled_calls,uncalled_refused;
static int actor_touches(const edict_t *x,const edict_t *e,int standing){
    int i;
    if(!x || x->free || x==e || (x!=sv_player && !is_actor(x)) || AW_MwscriptEdictDead((edict_t *)x))return 0;
    if(standing)return ((int)x->v.flags&FL_ONGROUND) && PROG_TO_EDICT(x->v.groundentity)==e;
    for(i=0;i<3;i++)if(x->v.absmin[i]>e->v.absmax[i]+1 || x->v.absmax[i]<e->v.absmin[i]-1)return 0;
    return 1;
}
static int uncalled_call(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                         const unsigned char *strings,int nstrings,aw_mwcell_t *result){
    edict_t *e;
    switch(function){
    /* --- batch 2 (v0.0.63, MWSCRIPT-GAPS-63) --- */
    case AWF_GETPCRUNNING:
        /* GetPCRunning (controlextensions.cpp OpGetPcRunning: running and moving): the player's last move (aw_move.c) */
        result->i=AW_MovePlayerRunning();return AW_MWVM_CALL_READ;
    case AWF_FORCEJUMP:case AWF_CLEARFORCEJUMP:case AWF_FORCEMOVEJUMP:case AWF_CLEARFORCEMOVEJUMP:
        /* ForceJump / ForceMoveJump and their Clear (controlextensions.cpp OpSetMovementFlag, OpClearMovementFlag:
         * Flag_ForceJump jumps, Flag_ForceMoveJump jumps while moving): the player's jump button held by the flag
         * (aw_move.c); another actor has no jump here: nothing */
        if(target!=AW_MWVM_PLAYER){uncalled_refused++;return 1;}
        if(function==AWF_FORCEJUMP || function==AWF_CLEARFORCEJUMP)aw_move_force_jump=function==AWF_FORCEJUMP;
        else aw_move_force_move_jump=function==AWF_FORCEMOVEJUMP;
        uncalled_calls++;return 1;
    case AWF_GETFORCEJUMP:result->i=target==AW_MWVM_PLAYER && aw_move_force_jump;return AW_MWVM_CALL_READ;
    case AWF_GETFORCEMOVEJUMP:result->i=target==AW_MWVM_PLAYER && aw_move_force_move_jump;return AW_MWVM_CALL_READ;
    case AWF_GETARMORTYPE:{
        /* GetArmorType SLOT (containerextensions.cpp OpGetArmorType: the armour in that equipment slot by its weight
         * class, 0 light, 1 medium, 2 heavy; -1 none or not armour): the player's slot (the slots are the original's
         * order, aw_inventory.h); an NPC's worn armour has no weight class in the actor table yet: -1 */
        aw_inventory_item_t it;int slot=count>=1?numbers[0].i:-1;
        result->i=-1;
        if(target==AW_MWVM_PLAYER && slot>=0 && slot<=AW_SLOT_AMMUNITION && AW_InventoryEquippedItem(slot,&it) &&
           it.category==AW_INV_ARMOUR && it.shield_class>=0 && it.shield_class<=2)result->i=it.shield_class;
        return AW_MWVM_CALL_READ;}
    case AWF_SAMEFACTION:{
        /* SameFaction (statsextensions.cpp OpSameFaction: the player is in the actor's faction) */
        char own[64];const char *f=actor_faction(instance,target,own,sizeof(own));
        result->i=f && AW_StandingRank(f)>=0;return AW_MWVM_CALL_READ;}
    case AWF_GETFACTIONREACTION:{
        /* GetFactionReaction FACTION1 FACTION2 (dialogueextensions.cpp OpGetFactionReaction): 1's reaction toward 2,
         * the dialogue table's with the scripts' changes (aw_dial.c) */
        const char *a=call_string(strings,nstrings,0),*b=call_string(strings,nstrings,1);
        result->i=a && b?AW_DialWindowReaction(a,b):0;return AW_MWVM_CALL_READ;}
    case AWF_REMOVEEFFECTS:case AWF_REMOVESPELLEFFECTS:{
        /* RemoveEffects EFFECT / RemoveSpellEffects SPELL (miscextensions.cpp OpRemoveEffects,
         * OpRemoveSpellEffects): the actor's active effects of that number / of that spell (the compiler's ASPT row)
         * end, each undone as at its end (aw_effects.c) */
        aw_actor_t *a;uint32_t owner;int n;
        if(count<1)return 1;
        if(target==AW_MWVM_PLAYER){a=player_record();owner=AW_ACTOR_PLAYER_REF;}
        else if((a=actor_of(instance,target,&e))!=NULL)owner=a->reference;
        else{uncalled_refused++;return 1;}
        n=function==AWF_REMOVEEFFECTS?AW_EffectsEnd(a,owner,numbers[0].i):a?AW_EffectsRemoveSource(a,numbers[0].i):0;
        if(n){if(target==AW_MWVM_PLAYER && a)player_store(a);AW_MwvmStateChanged();}
        uncalled_calls++;return 1;}
    case AWF_ADDSOULGEM:case AWF_DROPSOULGEM:{
        /* AddSoulGem CREATURE GEM (miscextensions.cpp OpAddSoulGem: a gem of that kind filled with the creature's
         * soul into the inventory) and DropSoulGem CREATURE (OpDropSoulGem: the first gem holding that soul leaves
         * the inventory; OpenMW lays it on the ground, here it is not laid down yet): the player's filled gems
         * (aw_actorstate.c AW_Gem*) */
        const char *creature=call_string(strings,nstrings,0),*gem=call_string(strings,nstrings,1);int row,i,soul;char id[40];
        if(target!=AW_MWVM_PLAYER || !creature || !AW_MwscriptActors() || (row=AW_ActorFind(creature))<0){
            uncalled_refused++;return 1;}
        if(function==AWF_ADDSOULGEM){
            /* AW_GemAdd gives the entry's index (0 for the first filled gem), -1 when refused (ADDSOULGEM-FIRST-GEM-73) */
            if(!gem || AW_GemAdd(gem,row)<0){uncalled_refused++;return 1;}
            AW_TX_CAUSE(("a script's AddSoulGem %s",creature));   /* DBG-GOLD-TRANSACTION-LOG-75 */
            AW_ItemAdd(&aw_state,gem,1);
            AW_TX_CAUSE_END();
        }else{
            for(i=0;i<AW_GemCount();i++)if(AW_GemAt(i,id,sizeof(id),&soul) && soul==row)break;
            if(i==AW_GemCount())return 1;
            AW_TX_CAUSE(("a script's DropSoulGem %s",creature));   /* DBG-GOLD-TRANSACTION-LOG-75 */
            AW_GemRemove(i);AW_ItemAdd(&aw_state,id,-1);
            AW_TX_CAUSE_END();
        }
        AW_MwvmStateChanged();uncalled_calls++;return 1;}
    case AWF_ENABLELEVELUPMENU:
        /* EnableLevelupMenu (guiextensions.cpp: the level-up window): opened when a level is due (aw_levelup.c, the
         * rest's own box); nothing when none is */
        AW_LevelupRested();uncalled_calls++;return 1;
    case AWF_GETCURRENTTIME:{
        /* GetCurrentTime (OpenMW 0.51 miscextensions.cpp OpGetCurrentTime: the GameHour global): the saved clock's
         * hour of the day (aw_clock.c, the global amiwind:clock:ms) */
        result->f=AW_ClockEnsure()?(float)AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")/3600000.0f:0;
        uncalled_calls++;return AW_MWVM_CALL_READ;}
    case AWF_GETMASSERPHASE:case AWF_GETSECUNDAPHASE:{
        /* GetMasserPhase / GetSecundaPhase (skyextensions.cpp; weather.cpp MoonModel: the day of the 24-day cycle in
         * steps of three, 0 full): the sky's own orbit of that moon on the saved clock (r_sky.c R_NightMoonOrbit) */
        float dir[3];int phase=0,ms=0,days=0;
        if(AW_ClockEnsure()){ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");days=AW_ClockDays();}
        R_NightMoonOrbit(function==AWF_GETSECUNDAPHASE,ms,days,dir,&phase);
        result->i=phase;uncalled_calls++;return AW_MWVM_CALL_READ;}
    case AWF_GETSTARTINGPOS:case AWF_GETSTARTINGANGLE:{
        /* GetStartingPos / GetStartingAngle AXIS (transformationextensions.cpp OpGetStartingPos, OpGetStartingAngle: the
         * reference's placed position and rotation): where a script's first move found it (SetAtStart's record), else
         * where it is now (never moved by a script on this map); the player: where he is */
        const char *axis=call_string(strings,nstrings,0);float game[3];int a,i;
        result->f=0;
        if(!axis || !(e=transform_target(instance,target)))return AW_MWVM_CALL_READ;
        a=tolower((unsigned char)axis[0]);i=e==sv_player?-1:start_find(e);
        if(function==AWF_GETSTARTINGANGLE){
            result->f=AW_MoveScriptAngle(i>=0?starts[i].angles:e==sv_player?sv_player->v.v_angle:e->v.angles,
                                         (unsigned char)a,actor_like(e));
        }else if(a>='x' && a<='z'){
            to_game_units(i>=0?starts[i].origin:e->v.origin,game);result->f=game[a-'x'];
        }
        uncalled_calls++;return AW_MWVM_CALL_READ;}
    case AWF_PCGET3RDPERSON:result->i=chase_active.value!=0;return AW_MWVM_CALL_READ;
    case AWF_PCFORCE1STPERSON:case AWF_PCFORCE3RDPERSON:
        /* PCForce1stPerson / PCForce3rdPerson (controlextensions.cpp OpPCForce1stPerson, OpPCForce3rdPerson): the
         * player's view switched as his own key does (the chase camera, aw_view.c) */
        Cvar_SetValue("chase_active",function==AWF_PCFORCE3RDPERSON);uncalled_calls++;return 1;
    case AWF_GETPCJUMPING:
        /* GetPCJumping (statsextensions.cpp OpGetPCJumping, Player::getJumping: from the jump until the landing): the
         * player off the ground and not swimming (a fall from a ledge counts too here) */
        result->i=sv_player && !((int)sv_player->v.flags&FL_ONGROUND) && sv_player->v.waterlevel<2 &&
                  !((int)sv_player->v.flags&FL_FLY);
        return AW_MWVM_CALL_READ;
    case AWF_GETSPELLREADIED:
        /* GetSpellReadied (miscextensions.cpp OpGetSpellReadied: the draw state is the spell): the player's readied
         * magic (aw_cast.c); another actor readies no spell outside its cast here: 0 */
        result->i=target==AW_MWVM_PLAYER?AW_CastReady()!=0:0;return AW_MWVM_CALL_READ;
    case AWF_GETSTANDINGACTOR:case AWF_GETCOLLIDINGACTOR:{
        /* GetStandingActor / GetCollidingActor (miscextensions.cpp; World::getActorStandingOn, getActorCollidingWith):
         * any actor, the player included, standing on the object's entity or touching its box (a unit apart) */
        vec3_t at;int n=locate(instance,target,at),i,hit=0;
        e=n>0?edict_of(n):NULL;
        if(e && !e->free){
            hit=actor_touches(sv_player,e,function==AWF_GETSTANDINGACTOR);
            for(i=1;!hit && i<sv.num_edicts;i++)hit=actor_touches(EDICT_NUM(i),e,function==AWF_GETSTANDINGACTOR);
        }else if(!e && sv.active){
            /* MWSCRIPT-ROTATE-NO-ENTITY-59 (v0.0.70): CHIM scenery without an entity by its own collision; before, 0 */
            for(i=1;!hit && i<sv.num_edicts;i++){
                edict_t *a=EDICT_NUM(i);
                if(a->free || (a!=sv_player && !is_actor(a)))continue;
                hit=placement_touch(instance,target,a,function==AWF_GETSTANDINGACTOR);
            }
        }
        result->i=hit;uncalled_calls++;return AW_MWVM_CALL_READ;}
    }
    return 0;
}
/* v0.0.63 (MWSCRIPT-GAPS-63 batch 3): the console group as script functions too (OpenMW 0.51 compiles them in any
 * script: miscextensions.cpp, consoleextensions, aiextensions.cpp OpToggleAI, transformationextensions.cpp
 * OpResetActors, userextensions.cpp). The original's console aliases run the same AmiWind line (aw_mwconsole.c);
 * the rest print to the console. Nothing resident (one counter). */
static void console_exec(const char *text);
static unsigned long console_group_calls;
static void show_global(int g){
    int type=0;const char *name=global_names+global_offsets[g];
    AW_MwvmGlobalName(g,&type);
    if(type==2)Con_Printf("%s = %g\n",name,(double)AW_MwvmGlobalFloat(g));
    else Con_Printf("%s = %ld\n",name,(long)AW_MwvmGlobalInt(g));
}
/* the instance of the object a call names (its own script's locals), -1 none */
static int object_instance(int instance,int target,edict_t **out){
    int k,n=AW_MwvmInstanceCount(),num;aw_mwvm_instance_t *in;edict_t *e=transform_entity(instance,target);
    *out=e;
    if(target==AW_MWVM_SELF)return instance;
    if(!e || e==sv_player)return -1;
    num=NUM_FOR_EDICT(e);
    for(k=0;k<n;k++)if((in=AW_MwvmInstance(k))!=NULL && (in->flags&AWI_USED) && !(in->flags&AWI_GLOBAL) && in->entity==num)
        return k;
    return -1;
}
static int console_group_call(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                              const unsigned char *strings,int nstrings,aw_mwcell_t *result){
    const char *s=call_string(strings,nstrings,0);char line[128];int g,k;edict_t *e;aw_mwvm_instance_t *in;
    (void)result;
    switch(function){
    case AWF_SHOW:{
        /* Show NAME (OpenMW OpShow: the variable's value on the console): a global by its name; a script local's name
         * is not kept in the engine (the compiler makes it a slot): ShowVars prints the locals by slot */
        if(!s)return 1;
        global_names_load();
        for(g=0;global_names && global_offsets && g<global_count;g++)
            if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],s)){show_global(g);break;}
        if(!global_names || !global_offsets || g>=global_count)
            Con_Printf("Show: %s is no global (a local's name is not kept: ShowVars lists the locals by slot)\n",s);
        console_group_calls++;return 1;}
    case AWF_SHOWVARS:case AWF_SV:
        /* ShowVars (OpenMW OpShowVars: the reference's local variables, else the globals): the object's script's
         * locals by slot (each shown as a whole number and as a fraction: the slot's type is the compiler's), the
         * player or no object: every global */
        if(target==AW_MWVM_SELF && (in=AW_MwvmInstance(instance))!=NULL && (in->flags&AWI_GLOBAL) && in->reference){
            /* CONSOLE-SHOWVARS-SCRATCH-INSTANCE-66, NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: a line on a named reference
             * runs on a scratch instance (console_begin), a dialogue result maybe on a parked one: those have no locals
             * of their own; the reference's own script's are shown, attached or parked (AW_MwvmLocalGet), as OpenMW's
             * ShowVars shows the reference's. It printed "script 0, 0 locals" for every named reference. The first
             * line keeps its form "ShowVars: script ROW, N locals" (the journeys read the row from it). */
            int script=-1,n,i;aw_mwcell_t v;char name[64];uint32_t ref=in->reference;
            if(!AW_MwvmLocalGet(ref,0,&script,&v))
                Con_Printf("ShowVars: reference %lu has no script locals here (no script attached or parked, or one "
                           "without locals)\n",(unsigned long)ref);
            else{
                n=AW_MwvmLocalCount(script);
                if(!read_string(AW_MwvmScriptName(script),name,sizeof(name)))Q_snprintf(name,sizeof(name),"%d",script);
                Con_Printf("ShowVars: script %d, %d locals (%s, reference %lu)\n",script,n,name,(unsigned long)ref);
                for(i=0;i<n;i++)if(AW_MwvmLocalGet(ref,i,&script,&v))
                    Con_Printf("  local %d = %ld / %g\n",i,(long)v.i,(double)v.f);
            }
        }else if(target!=AW_MWVM_PLAYER && (k=object_instance(instance,target,&e))>=0 && (in=AW_MwvmInstance(k))!=NULL){
            int n=AW_MwvmLocalCount(in->script),i;aw_mwcell_t v;
            Con_Printf("ShowVars: script %d, %d locals\n",(int)in->script,n);
            for(i=0;i<n;i++){v=AW_MwvmLocal(k,i);Con_Printf("  local %d = %ld / %g\n",i,(long)v.i,(double)v.f);}
        }else if(target!=AW_MWVM_PLAYER && target!=AW_MWVM_SELF){
            Con_Printf("ShowVars: the object has no script here\n");
        }else{
            global_names_load();
            for(g=0;global_names && global_offsets && g<global_count;g++)if(global_offsets[g]>=0)show_global(g);
        }
        console_group_calls++;return 1;
    case AWF_TOGGLESCRIPTS:
        /* ToggleScripts (OpenMW OpToggleScripts): the compiled scripts off and on, the dbg mwscript switch */
        Cvar_SetValue(mwscript.name,mwscript.value?0.0f:1.0f);
        Con_Printf("Scripts %s\n",mwscript.value?"on":"off");console_group_calls++;return 1;
    case AWF_TOGGLEAI:case AWF_TAI:
        /* ToggleAI (OpenMW OpToggleAI: the actors' AI processing off and on): the walking packages ("chim actors
         * ambient off" keeps every actor standing); the combat layer is its own */
        console_exec(AW_AmbientEnabled()?"chim actors ambient off":"chim actors ambient on");
        console_group_calls++;return 1;
    case AWF_RESETACTORS:case AWF_RA:{
        /* ResetActors (OpenMW World::resetActors): the actors a script moved back where the map put them (SetAtStart's
         * record), then every walker of the map at its spawn spot, choosing again (aw_ambient.c) */
        int i,n=0;
        for(i=0;i<STARTS;i++)if(starts[i].ref && starts[i].map==attached_map && starts[i].entity>0 &&
                                 starts[i].entity<sv.num_edicts){
            e=EDICT_NUM(starts[i].entity);
            if(e->free || !is_actor(e))continue;
            VectorCopy(starts[i].origin,e->v.origin);VectorCopy(starts[i].angles,e->v.angles);SV_LinkEdict(e,false);n++;
        }
        n+=AW_AmbientResetActors();
        Con_Printf("ResetActors: %d actors back at their start\n",n);console_group_calls++;return 1;}
    case AWF_OUTPUTREFINFO:case AWF_ORI:{
        /* OutputRefInfo (OpenMW OpOutputRefInfo... the reference's id, number, place and script on the console) */
        float game[3];eval_t *v,*scale;uint32_t ref=transform_reference(instance,target);
        k=target==AW_MWVM_PLAYER?-1:object_instance(instance,target,&e);
        if(target==AW_MWVM_PLAYER)e=sv_player;
        if(!e){Con_Printf("OutputRefInfo: no such reference here\n");return 1;}
        v=field_source(e);scale=GetEdictFieldValue(e,"aw_scale");
        to_game_units(e->v.origin,game);
        Con_Printf("RefID: %s\nRefNum: %lu\nPosition: %g %g %g\nAngle Z: %g\nScale: %g\nScript: %d\n",
                   e==sv_player?"player":v && v->string?pr_strings+v->string:"(none)",(unsigned long)ref,
                   (double)game[0],(double)game[1],(double)game[2],(double)e->v.angles[1],
                   (double)(scale && scale->_float>0?scale->_float:1.0f),
                   k>=0 && (in=AW_MwvmInstance(k))!=NULL?(int)in->script:-1);
        console_group_calls++;return 1;}
    case AWF_USER1:case AWF_USER2:case AWF_USER3:case AWF_USER4:
        /* User1..User4 (OpenMW userextensions.cpp: the developers' test hooks, no game effect): the name on the console */
        Con_Printf("User%d\n",function-AWF_USER1+1);console_group_calls++;return 1;
    /* the original's console aliases (aw_mwconsole.c aliases[]): the same AmiWind line from a script */
    case AWF_TOGGLECOLLISION:case AWF_TCL:console_exec("noclip");console_group_calls++;return 1;
    case AWF_TOGGLEGODMODE:case AWF_TGM:console_exec("dbg god");console_group_calls++;return 1;
    case AWF_TOGGLEMENUS:case AWF_TM:console_exec("dbg killhud");console_group_calls++;return 1;
    case AWF_TOGGLEVANITYMODE:case AWF_TVM:console_exec("dbg vanitycam on");console_group_calls++;return 1;
    case AWF_FIXME:console_exec("dbg unstuck");console_group_calls++;return 1;
    case AWF_CENTERONCELL:case AWF_COC:
        if(!s)return 1;
        Q_snprintf(line,sizeof(line),"dbg tp \"%s\"",s);console_exec(line);console_group_calls++;return 1;
    case AWF_CENTERONEXTERIOR:case AWF_COE:
        /* an exterior cell's grid X, Y: its centre (as the console's coe) */
        if(count<2)return 1;
        Q_snprintf(line,sizeof(line),"dbg tp %ld %ld",(long)numbers[0].i*8192L+4096L,(long)numbers[1].i*8192L+4096L);
        console_exec(line);console_group_calls++;return 1;
    }
    return 0;
}
static int gap_call(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                    const unsigned char *strings,int nstrings,aw_mwcell_t *result){
    int k;
    if(function==AWF_RESURRECT)return resurrect(instance,target);
    if(function==AWF_HITONME){result->i=hit_on_me(instance,target,call_string(strings,nstrings,0));
                              return AW_MWVM_CALL_READ;}
    if(function==AWF_DROP){
        /* Drop ITEM COUNT (OpenMW 0.51 miscextensions.cpp OpDrop: the actor's COUNT of the item leave its inventory,
         * World::dropObjectOnGround lays them at its feet): what the actor had of it, at most COUNT, goes; each piece
         * is made on the ground at the actor's feet as PlaceAtMe makes a carried item (place_here, kept on the world
         * change list), at most PLACE_COPIES; the compiler hands the AITM and PLAC rows */
        vec3_t base,local;place_row_t r;int n,had,left,made=0;edict_t *e;float yaw=0;
        if(count<3 || numbers[0].i<1 || !place_row(numbers[2].i,&r)){places_refused++;return 1;}
        if((n=locate(instance,target,base))<0){places_refused++;return 1;}
        e=n>0?edict_of(n):NULL;
        if(e && !e->free){base[2]+=e->v.mins[2];yaw=e==sv_player?e->v.v_angle[1]:e->v.angles[1];}
        had=host_item(instance,target,0,numbers[1].i,0);
        AW_TX_CAUSE(("a script's Drop: laid at the actor's feet"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        left=host_item(instance,target,2,numbers[1].i,numbers[0].i);
        AW_TX_CAUSE_END();
        n=had-left;if(n>PLACE_COPIES)n=PLACE_COPIES;
        place_spot(base,yaw,0,0,0,local);
        for(k=0;k<n;k++)made+=place_here(numbers[2].i,&r,local,yaw);
        places+=(unsigned long)made;drops++;
        AW_MwvmStateChanged();return 1;
    }
    if(function==AWF_HURTSTANDINGACTOR){
        /* HurtStandingActor HEALTH-A-SECOND (OpenMW 0.51 miscextensions.cpp OpHurtStandingActor, World::
         * hurtStandingActors: every actor standing on the object loses that health times the frame's duration, not in
         * menus, not the player in god mode): the player standing on the object's entity; the lava volume's own damage
         * holds back meanwhile (aw_lava.c). MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 (v0.0.70): a placement a room draws
         * as scenery without an entity hurts whoever stands on it by its own collision, the player, people and
         * creatures; before, no one. (The game's lava pools and the Clockwork City's hot oil are no such placement:
         * their activator becomes the lava liquid, docs/LAVA.md, which the volume's rule covers.) */
        vec3_t at;int n=locate(instance,target,at);edict_t *e=n>0?edict_of(n):NULL;float hurt;
        if(!e){
            if(host_menu_mode() || count<1)return 1;
            if(hurt_touching(instance,target,1,numbers[0].f*(float)host_frametime,"lava"))aw_lava_script_hurt=realtime;
            return 1;
        }
        if(e->free || !sv_player || host_menu_mode() || !((int)sv_player->v.flags&FL_ONGROUND) ||
           PROG_TO_EDICT(sv_player->v.groundentity)!=e || sv_player->v.health<=0 ||
           ((int)sv_player->v.flags&FL_GODMODE) || count<1)return 1;
        hurt=numbers[0].f*(float)host_frametime;
        if(hurt>0){AW_CombatHurtPlayer(hurt,"lava");aw_lava_script_hurt=realtime;hurts++;}
        return 1;
    }
    if(function==AWF_HURTCOLLIDINGACTOR || function==AWF_GETCOLLIDINGPC){
        /* GetCollidingPC / HurtCollidingActor HEALTH-A-SECOND (OpenMW 0.51 miscextensions.cpp OpGetCollidingPc,
         * OpHurtCollidingActor; World::getPlayerCollidingWith, hurtCollidingActors): the player's box touching the
         * object's (a unit apart at most), as HurtStandingActor's rule above (not in menus, not in god mode) */
        vec3_t at;int n=locate(instance,target,at),i,touch;edict_t *e=n>0?edict_of(n):NULL;float hurt;
        touch=e && !e->free && sv_player && e!=sv_player;
        for(i=0;i<3 && touch;i++)
            if(sv_player->v.absmin[i]>e->v.absmax[i]+1 || sv_player->v.absmax[i]<e->v.absmin[i]-1)touch=0;
        if(!e && sv_player){
            /* INVISIBLE-WALLS-NOT-BUILT-68 (v0.0.68): a solid box without an entity (aw_barrier.c, a collision marker
             * outside the opening such as Mournhold's lids, whose ExitBlockMessage reads this): met by the player's move
             * in the last tenth of a second */
            int AW_BarrierTouching(unsigned int reference);
            uint32_t ref=transform_reference(instance,target);
            touch=ref && AW_BarrierTouching(ref);
            /* MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 (v0.0.70): any other placement without an entity by its own
             * collision (the spikes, dicers and tenderizer of the Clockwork City); HurtCollidingActor hurts everyone
             * touching it, the player, people and creatures (OpenMW hurtCollidingActors), not only the player */
            if(function==AWF_HURTCOLLIDINGACTOR && !touch){
                if(!host_menu_mode() && count>=1)hurt_touching(instance,target,0,numbers[0].f*(float)host_frametime,"a trap");
                return 1;
            }
            if(!touch)touch=placement_touch(instance,target,sv_player,0);
        }
        if(function==AWF_GETCOLLIDINGPC){result->i=touch;return AW_MWVM_CALL_READ;}
        if(!touch || host_menu_mode() || sv_player->v.health<=0 || ((int)sv_player->v.flags&FL_GODMODE) || count<1)return 1;
        hurt=numbers[0].f*(float)host_frametime;
        if(hurt>0){AW_CombatHurtPlayer(hurt,"lava");hurts++;}
        return 1;
    }
    if((k=uncalled_call(instance,target,function,numbers,count,strings,nstrings,result))!=0)return k;   /* v0.0.63, MWSCRIPT-GAPS-63 */
    if((k=console_group_call(instance,target,function,numbers,count,strings,nstrings,result))!=0)return k;   /* batch 3 */
    if(function==AWF_GETSTAT){result->i=0;return AW_MWVM_CALL_READ;}   /* OpenMW OpGetStat: a dummy, 0 */
    if(function==AWF_GETWEAPONTYPE){
        /* GetWeaponType (containerextensions.cpp OpGetWeaponType): the right hand's weapon type, -1 none: the player's
         * equipped weapon (aw_inventory.c), an NPC's record weapon (aw_actorstate.c AW_ActorWeaponType) */
        edict_t *e;aw_actor_t *a;
        if(target==AW_MWVM_PLAYER){result->i=AW_InventoryEquippedWeaponType();return AW_MWVM_CALL_READ;}
        a=actor_of(instance,target,&e);
        result->i=!a?-1:a->reference==AW_ACTOR_PLAYER_REF?AW_InventoryEquippedWeaponType():AW_ActorWeaponType(a->base);
        return AW_MWVM_CALL_READ;
    }
    if(function==AWF_GETWATERLEVEL){
        /* GetWaterLevel (OpenMW 0.51 apps/openmw/mwscript/cellextensions.cpp OpGetWaterLevel, lines 181-199): 0
         * outdoors (the original's oddity), the room's own level in a room whose cell has the water flag, the lowest
         * float in a room without it. GETWATERLEVEL-COLUMN-NOT-ROOM-67 (v0.0.68): the level is the room's row of the
         * script file's WATR section (water_room_attach), one stored read; before, the top of the water in the
         * player's column, 0 where the column had none (a room whose water lies under every placement has no water
         * in its map: Old Mournhold: Temple Sewers West read 0 for its -1500, and its scripts took the room for
         * flooded). An older file without the rows keeps that column walk. */
        int x,y,where;vec3_t p;float game[3];int k2,in;
        result->f=0;
        if(!sv.active || !sv_player)return AW_MWVM_CALL_READ;
        where=host_player_cell(&x,&y);
        if(water_table){
            water_reads++;
            result->f=AW_WaterReading(where==2?AW_WATER_ROOM:where==1?AW_WATER_OUTDOORS:AW_WATER_NOWHERE,room_water,
                                      room_water_level);
            return AW_MWVM_CALL_READ;
        }
        if(where!=2)return AW_MWVM_CALL_READ;
        water_column_reads++;
        VectorCopy(sv_player->v.origin,p);
        in=SV_PointContents(p)<=CONTENTS_WATER && SV_PointContents(p)>=CONTENTS_LAVA;
        for(k2=0;k2<1024;k2++){   /* two units a step: down to the water, or up out of it */
            int c=SV_PointContents(p),w=c<=CONTENTS_WATER && c>=CONTENTS_LAVA;
            if(in?!w:w)break;
            p[2]+=in?2:-2;
        }
        if(k2>=1024)return AW_MWVM_CALL_READ;
        to_game_units(p,game);result->f=game[2];
        return AW_MWVM_CALL_READ;
    }
    if(function==AWF_SETWATERLEVEL || function==AWF_MODWATERLEVEL){
        /* SetWaterLevel / ModWaterLevel (OpenMW 0.51 apps/openmw/mwscript/cellextensions.cpp OpSetWaterLevel and
         * OpModWaterLevel, lines 201-245; mwworld/worldimp.cpp setWaterHeight, lines 1881-1885): the player's room's
         * level set to VALUE or moved by it, its surface and what lies under water following. MWSCRIPT-WATER-LEVEL-
         * STATIC-67 (v0.0.68): the level is the room's named fact (water_room_attach reads it back), the room world's
         * water plane moves (aw_water.c), the scripts that read the level wake. Outdoors OpenMW stops the script with
         * an error, and a room without the water flag saves no level: both are counted here and change nothing. */
        int x,y,where;char id[32];float level;
        if(count<1)return 1;
        where=host_player_cell(&x,&y);
        if(!water_table || !AW_WaterCallChanges(where==2?AW_WATER_ROOM:AW_WATER_OUTDOORS,room_water)){
            if(where==2)water_refused_dry++;else water_refused_outside++;
            return 1;
        }
        level=AW_WaterLevelAfter(function==AWF_MODWATERLEVEL,room_water_level,numbers[0].f);
        if(!(level==level) || level>1.0e9f || level<-1.0e9f){water_refused_dry++;return 1;}
        water_sets++;
        if(level!=room_water_level){
            room_water_level=level;
            AW_WaterFactId(id,(unsigned long)map_room);
            if(!AW_LedgerFactSet(&aw_ledger,id,(int32_t)AW_WaterFactValue(level)))water_fact_full++;
            if(AW_WaterPlaneMovable())AW_WaterPlaneSet(level*0.25f+room_shift[2]);
            AW_MwvmStateChanged();
        }
        return 1;
    }
    if(function==AWF_HASSOULGEM){result->i=soul_gems(function,target,call_string(strings,nstrings,0),0);
                                 return AW_MWVM_CALL_READ;}
    if(function==AWF_REMOVESOULGEM){
        soul_gems(function,target,call_string(strings,nstrings,0),count>=1 && numbers[0].i>0?numbers[0].i:1);return 1;}
    for(k=0;k<(int)(sizeof(resists)/sizeof(resists[0]));k++){
        edict_t *e;aw_actor_t *a=NULL;uint32_t owner;
        if(function!=resists[k].get && function!=resists[k].set && function!=resists[k].mod)continue;
        result->i=0;
        if(target==AW_MWVM_PLAYER)owner=AW_ACTOR_PLAYER_REF;
        else if((a=actor_of(instance,target,&e))!=NULL)owner=a->reference;
        else{resist_refused++;return function==resists[k].get?AW_MWVM_CALL_READ:1;}
        if(function==resists[k].get){
            float v=resist_value(owner,k);
#ifdef AW_COMBAT_EFFECT_MAGNITUDE
            if(k>=RESIST_PASSIVE_FIRST)
                v+=passive_of(target==AW_MWVM_PLAYER?player_record():a,owner,resists[k].effect);
#endif
            result->i=(int)v;resist_calls++;return AW_MWVM_CALL_READ;}
        if(count<1)return 1;
        if(!AW_EffectsBaseModify(owner,resists[k].effect,(float)(function==resists[k].mod?numbers[0].i:
                                                                  numbers[0].i-(int)resist_value(owner,k)))){
            resist_refused++;Con_DPrintf("MWScript: a resistance change not kept (effects full)\n");return 1;}
        resist_calls++;AW_MwvmStateChanged();return 1;
    }
    switch(function){
    case AWF_FADEIN:case AWF_FADEOUT:
        /* FadeIn / FadeOut SECONDS (OpenMW OpFadeIn, OpFadeOut): to none / to black from the fade of the moment */
        V_ScreenFade(function==AWF_FADEOUT?1.0f:0.0f,count>=1?numbers[0].f:0);fades++;return 1;
    case AWF_FADETO:
        /* FadeTo PERCENT SECONDS (OpenMW OpFadeTo: the percent of black, the whole number of it) */
        if(count<2)return 1;
        V_ScreenFade((float)(int)numbers[0].f/100.0f,numbers[1].f);fades++;return 1;
    case AWF_FORCESNEAK:case AWF_CLEARFORCESNEAK:case AWF_GETFORCESNEAK:{
        vec3_t at;int n,i,set=function==AWF_FORCESNEAK;uint32_t ref;
        if(target==AW_MWVM_PLAYER){
            if(function==AWF_GETFORCESNEAK){result->i=aw_move_force_sneak!=0;return AW_MWVM_CALL_READ;}
            if(aw_move_force_sneak!=set){aw_move_force_sneak=set;AW_MwvmStateChanged();}
            forced_calls++;return 1;
        }
        n=locate(instance,target,at);
        ref=n>0?ref_of_edict(edict_of(n)):0;
        if(!ref)ref=target_reference(instance,target);
        i=forced_find(ref);
        if(function==AWF_GETFORCESNEAK){result->i=i>=0;return AW_MWVM_CALL_READ;}
        if(!ref){forced_refused++;return 1;}
        if(set && i<0){
            for(i=0;i<FORCED && forced_sneak[i];i++);
            if(i==FORCED){forced_refused++;Con_DPrintf("MWScript: a ForceSneak not kept (32 at most)\n");return 1;}
            forced_sneak[i]=ref;forced_sneak_count();AW_MwvmStateChanged();
        }else if(!set && i>=0){forced_sneak[i]=0;forced_sneak_count();AW_MwvmStateChanged();}
        forced_calls++;return 1;}
    case AWF_FORCERUN:case AWF_CLEARFORCERUN:case AWF_GETFORCERUN:{
        /* v0.0.63 (MWSCRIPT-GAPS-63): as the sneak above, the run flag (OpenMW OpSetMovementFlag Flag_ForceRun) */
        vec3_t at;int n,i,set=function==AWF_FORCERUN;uint32_t ref;
        if(target==AW_MWVM_PLAYER){
            if(function==AWF_GETFORCERUN){result->i=aw_move_force_run!=0;return AW_MWVM_CALL_READ;}
            if(aw_move_force_run!=set){aw_move_force_run=set;AW_MwvmStateChanged();}
            forced_calls++;return 1;
        }
        n=locate(instance,target,at);
        ref=n>0?ref_of_edict(edict_of(n)):0;
        if(!ref)ref=target_reference(instance,target);
        i=forced_run_find(ref);
        if(function==AWF_GETFORCERUN){result->i=i>=0;return AW_MWVM_CALL_READ;}
        if(!ref){forced_refused++;return 1;}
        if(set && i<0){
            for(i=0;i<FORCED && forced_run[i];i++);
            if(i==FORCED){forced_refused++;Con_DPrintf("MWScript: a ForceRun not kept (32 at most)\n");return 1;}
            forced_run[i]=ref;AW_MwvmStateChanged();
        }else if(!set && i>=0){forced_run[i]=0;AW_MwvmStateChanged();}
        forced_calls++;return 1;}
    case AWF_TURNMOONRED:case AWF_TURNMOONWHITE:
        /* v0.0.63 (MWSCRIPT-GAPS-63; OpenMW skyextensions.cpp OpTurnMoonRed / OpTurnMoonWhite, sky.cpp setMoonColour):
         * Secunda in the script colour or white, kept in the saved named facts (aw_story.c) */
        if(AW_MoonRed()!=(function==AWF_TURNMOONRED)){
            if(!AW_MoonRedSet(function==AWF_TURNMOONRED)){Con_DPrintf("MWScript: the moon colour not kept (named facts full)\n");return 1;}
            AW_MwvmStateChanged();
        }
        moon_calls++;return 1;
    case AWF_HASITEMEQUIPPED:{
        /* v0.0.63 (MWSCRIPT-GAPS-63; OpenMW containerextensions.cpp OpHasItemEquipped: 1 when any equipment slot holds
         * the item, compared without case): the player's slots (aw_inventory.c); an NPC's worn or held entries of its
         * record's list, by the item's AITM row the compiler hands (aw_actorstate.c AW_ActorWearsItem) */
        const char *id=call_string(strings,nstrings,0);int slot;
        result->i=0;
        if(!id)return AW_MWVM_CALL_READ;
        if(target!=AW_MWVM_PLAYER){
            edict_t *e;aw_actor_t *a=actor_of(instance,target,&e);
            if(!a || count<1){equipped_missed++;return AW_MWVM_CALL_READ;}
            result->i=AW_ActorWearsItem(a,numbers[0].i);equipped_calls++;return AW_MWVM_CALL_READ;
        }
        for(slot=0;slot<AW_INVENTORY_SLOTS;slot++)if(aw_state.inventory.equipped[slot][0] &&
                                            !Q_strcasecmp(aw_state.inventory.equipped[slot],(char *)id)){result->i=1;break;}
        equipped_calls++;return AW_MWVM_CALL_READ;}
    }
    return 0;
}
/* SPELL-EFFECTS-57: the compiler's SPFX row ROW (every effect a Fortify, Drain, Damage or Restore of a stat, a cure,
 * or a passive effect by its number) lands on the player, each magnitude rolled once; 0 when the row is not there.
 * Cast and ExplodeSpell share it (v0.0.63). */
static unsigned long explodes,explodes_missed;   /* v0.0.63, MWSCRIPT-GAPS-63 */
static unsigned long casts_on,casts_missed;      /* v0.0.64: Cast on anything but the player */
/* OPENING-WEATHER-NOT-CLOUDY-63: the NGWE rows (awms.py: u16 region catalogue index, u8 weather, u8 0), the weather
 * a carried new-game script sets (CharGen: Bitter Coast Region cloudy), set as its ChangeWeather would (aw_weather.c) */
static void new_game_weather(void){
    uint32_t off,rows,bytes,i;
    if(!resident || !AW_MwvmSection("NGWE",&off,&rows,&bytes) || off+bytes>resident_bytes || 4ul*rows>bytes)return;
    for(i=0;i<rows;i++){
        const unsigned char *r=resident+off+4*i;
        if(AW_WeatherChangeByScript((r[0]<<8)|r[1],r[2]))weather_calls++;else weather_refused++;
    }
}
/* OPENING-FIGHTING-ON-BEFORE-PAPERS-66: the NGCS rows (awms.py: u16 the switches turned off, u16 those turned on;
 * aw_story.h AW_CONTROL_* bits), the control switches a carried new-game script sets on its first run (CharGen:
 * DisablePlayerControls, -Jumping, -ViewSwitch, VanityMode, -Fighting, -Magic), set as its calls would
 * (AW_StoryNewGameControls: only at the opening's start). Not on the census type legacy path: its hand-written
 * registration holds the scripts that switch them on again (census_scripts). */
static unsigned long new_game_switches,new_game_switches_skipped;
static void new_game_controls(void){
    uint32_t off,rows,bytes,i;
    if(!resident || !AW_MwvmSection("NGCS",&off,&rows,&bytes) || off+bytes>resident_bytes || 4ul*rows>bytes)return;
    for(i=0;i<rows;i++){
        const unsigned char *r=resident+off+4*i;
        if(!AW_CensusLegacy() && AW_StoryNewGameControls((r[0]<<8)|r[1],(r[2]<<8)|r[3]))new_game_switches++;
        else new_game_switches_skipped++;
    }
    if(rows)AW_MwvmStateChanged();
}
static int land_spfx(int row){
    uint32_t off,rows,bytes;int e;aw_actor_t *p=player_record();
    if(!p || !AW_MwvmSection("SPFX",&off,&rows,&bytes) || row<0 || (uint32_t)row>=rows ||
       off+bytes>resident_bytes)return 0;
    {const unsigned char *h=resident+off+4*row;int first=(h[0]<<8)|h[1],nfx=h[2];
     for(e=0;e<nfx;e++){
         const unsigned char *x=resident+off+4*rows+8*(first+e);int lo=(x[4]<<8)|x[5],hi=(x[6]<<8)|x[7];
         float m=(float)(hi>lo?lo+AW_Roll(hi-lo+1):lo);
         if(x[0]==4){   /* a cure: the spells of that type go, their effects undone (0: Cure Poison, no poison state yet) */
             if(x[1])AW_SpellStoreRemoveType(p,x[1]);
             cures++;continue;
         }
         if(x[0]==5){   /* MWSCRIPT-UNPLACED-ATTACH-62: an effect with no attribute or skill, by its number
                         * (Shield, a resistance, Levitate, Fortify Attack: the shrines' blessings) */
             /* WATER-WALKING-DEEP-CAST-NOT-REFUSED-68: a script's Cast of Water Walking meets the same check as the
              * player's own cast (AW_MwscriptLand) */
             if(x[1]==AW_EFFECT_WATER_WALKING && !AW_WaterWalkCastable(sv_player)){
                 water_walk_casts_refused++;AW_MsgBoxShow(invalid_effect_text(),NULL,0);continue;
             }
             if(AW_EffectsLand(p,x[1],AW_EFFECT_NO_ARG,m,(float)((x[2]<<8)|x[3]),AW_EFFECT_NO_SOURCE))effects_cast++;
             continue;
         }
         if(AW_EffectsAdd(p,x[0],x[1],m,(float)((x[2]<<8)|x[3])))effects_cast++;
     }}
    player_store(p);AW_MwvmStateChanged();
    return 1;
}
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the travel INSTANCE's run just ordered for E, for its record (aw_ambient.c
 * travel_by; diagnostics only): the script that ran it, the quest that run named before (aw_mwvm.c AW_MwvmRunTopic)
 * with that quest's index now, and the dialogue answer whose result it ran in (aw_dialwin.c AW_DialResultOrigin: its
 * topic and its entry in the dialogue table; the INFO's own id is not in the shipped table) */
static void travel_origin(edict_t *e,int instance){
    char name[32],dialogue[32];long entry=-1;aw_mwvm_instance_t *in=AW_MwvmInstance(instance);
    int topic=AW_MwvmRunTopic(),known=topic>=0 && topic<AW_MwvmTopicCount() && topic_values;
    if(!in || !read_string(AW_MwvmScriptName(in->script),name,sizeof(name)))name[0]=0;
    if(!AW_DialResultOrigin(dialogue,sizeof(dialogue),&entry))entry=-1;
    aw_mwscript_travel_by(e,name,known?topic:-1,known?topic_names+topic_offsets[topic]:NULL,
                          known?(long)host_journal_get(topic):-1,entry>=0?dialogue:NULL,entry);
}
static int host_call(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                     const unsigned char *strings,int nstrings,aw_mwcell_t *result){
    char own[64];const char *faction;int value=count>0?numbers[0].i:0,verb,bit;
    if((bit=control_function(function,&verb))!=0){
        int before=AW_ControlsDisabled();
        if(verb==2){result->i=!AW_ControlAllowed(bit);return AW_MWVM_CALL_READ;}
        if(!AW_ControlSet(bit,verb==1)){control_refused++;Con_DPrintf("MWScript: a control switch not kept (named facts full)\n");return 0;}
        control_calls++;
        if(AW_ControlsDisabled()!=before)AW_MwvmStateChanged();   /* a script that repeats the call each frame wakes no one */
        return 1;
    }
    if((bit=small_call(instance,target,function,numbers,count,strings,nstrings,result))!=0)return bit;   /* v0.0.62 */
    if((bit=gap_call(instance,target,function,numbers,count,strings,nstrings,result))!=0)return bit;   /* MWSCRIPT-GAP-FUNCTIONS-62 */
    switch(function){
    /* CRIME-59 (aw_crime.h): OnMurder (OpenMW statsextensions.cpp OpOnMurder: 1 once after the actor's murder was
     * reported), PayFine / PayFineThief / GotoJail (miscextensions.cpp OpPayFine, OpPayFineThief, OpGoToJail),
     * GetPCInJail (OpGetPcInJail) */
    case AWF_ONMURDER:{
        vec3_t at;int n=locate(instance,target,at);edict_t *e=n>0?edict_of(n):NULL;eval_t *r=e?field_ref(e):NULL;
        result->i=r && r->_float>0 && AW_CrimeOnMurder((unsigned long)r->_float);
        return AW_MWVM_CALL_READ;}
    case AWF_PAYFINE:case AWF_PAYFINETHIEF:
        AW_CrimePayFine(function==AWF_PAYFINE);standing_calls++;AW_MwvmStateChanged();return 1;
    case AWF_GOTOJAIL:AW_CrimeGoToJail();standing_calls++;AW_MwvmStateChanged();return 1;
    case AWF_GETPCINJAIL:result->i=AW_CrimeInJail();return AW_MWVM_CALL_READ;
    case AWF_GETPCCRIMELEVEL:result->f=(float)AW_StandingCrime();standing_calls++;return AW_MWVM_CALL_READ;
    case AWF_SETPCCRIMELEVEL:case AWF_MODPCCRIMELEVEL:
        if(count<1)return 0;
        if(function==AWF_SETPCCRIMELEVEL)AW_StandingSetCrime((int)numbers[0].f);else AW_StandingModCrime((int)numbers[0].f);
        standing_calls++;AW_MwvmStateChanged();return 1;
    case AWF_GETREPUTATION:case AWF_SETREPUTATION:case AWF_MODREPUTATION:
        if(target!=AW_MWVM_PLAYER){
            /* a person's own reputation (MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68, person_reputation above): read,
             * set or changed on that reference (a dialogue result's implicit one: the speaker), kept and saved */
            edict_t *e;aw_actor_t *a=actor_of(instance,target,&e);int now=person_reputation(a);
            if(now<0){standing_misses++;return 0;}
            if(function==AWF_GETREPUTATION){result->i=now;standing_calls++;return AW_MWVM_CALL_READ;}
            if(!person_reputation_set(a,function==AWF_SETREPUTATION?value:now+value)){standing_misses++;return 0;}
            standing_calls++;AW_MwvmStateChanged();return 1;
        }
        standing_calls++;
        if(function==AWF_GETREPUTATION){result->i=AW_StandingReputation();return AW_MWVM_CALL_READ;}
        AW_StandingSetReputation(function==AWF_SETREPUTATION?value:AW_StandingReputation()+value);
        AW_MwvmStateChanged();return 1;
    case AWF_GETPCRANK:case AWF_PCRAISERANK:case AWF_PCLOWERRANK:case AWF_PCJOINFACTION:
    case AWF_PCEXPELLED:case AWF_PCEXPELL:case AWF_PCCLEAREXPELLED:
        faction=call_string(strings,nstrings,0);
        if(!faction)faction=actor_faction(instance,target,own,sizeof(own));
        standing_calls++;
        if(function==AWF_GETPCRANK){result->i=faction?AW_StandingRank(faction):-1;return AW_MWVM_CALL_READ;}
        if(function==AWF_PCEXPELLED){result->i=faction?AW_StandingExpelled(faction):0;return AW_MWVM_CALL_READ;}
        if(!faction)return 1;              /* a factionless speaker: nothing to change (OpenMW) */
        if(function==AWF_PCRAISERANK)AW_StandingRaise(faction);
        else if(function==AWF_PCLOWERRANK)AW_StandingLower(faction);
        else if(function==AWF_PCJOINFACTION)AW_StandingJoin(faction);
        else AW_StandingSetExpelled(faction,function==AWF_PCEXPELL);
        AW_MwvmStateChanged();return 1;
    case AWF_RAISERANK:case AWF_LOWERRANK:{
        /* RaiseRank / LowerRank on an NPC (OpenMW 0.51 statsextensions.cpp OpRaiseRank, OpLowerRank): the NPC's rank in
         * its own faction; nothing on the player or a factionless NPC; a rank changed before goes on from there, else
         * from its record's; LowerRank stops at 0, RaiseRank has no top (the saved byte has: AW_LEDGER_RANK_TOP). Kept
         * on the world change list by the NPC's reference (CELL-CHANGES-59), saved; the dialogue reads it. */
        edict_t *e;aw_actor_t *a=target==AW_MWVM_PLAYER?NULL:actor_of(instance,target,&e);
        int r=npc_rank_change(a,function==AWF_RAISERANK);
        if(r==-2){Con_DPrintf("MWScript: an NPC rank not kept (list full)\n");return 0;}
        if(r<0){standing_misses++;return 1;}
        standing_calls++;AW_MwvmStateChanged();return 1;}
    case AWF_GETPCFACREP:case AWF_SETPCFACREP:case AWF_MODPCFACREP:
        faction=call_string(strings,nstrings,0);
        if(!faction)faction=actor_faction(instance,target,own,sizeof(own));
        standing_calls++;
        if(function==AWF_GETPCFACREP){result->i=faction?AW_StandingFactionReputation(faction):0;return AW_MWVM_CALL_READ;}
        if(!faction || count<1)return 1;
        AW_StandingSetFactionReputation(faction,function==AWF_SETPCFACREP?value:AW_StandingFactionReputation(faction)+value);
        AW_MwvmStateChanged();return 1;
    case AWF_MODFACTIONREACTION:case AWF_SETFACTIONREACTION:{
        /* ModFactionReaction / SetFactionReaction FACTION1 FACTION2 VALUE: faction 1's reaction toward faction 2 */
        const char *a=call_string(strings,nstrings,0),*b=call_string(strings,nstrings,1);
        if(!a || !b || count<1)return 0;
        if(!AW_DialReactionChange(a,b,numbers[count-1].i,function==AWF_SETFACTIONREACTION)){
            Con_DPrintf("MWScript: faction reaction changes are full (32); %s toward %s not kept\n",a,b);return 0;}
        AW_MwvmStateChanged();return 1;}
    case AWF_CLEARINFOACTOR:
        if(!aw_dial_result_clear)return 0;   /* outside a conversation: nothing */
        aw_dial_result_clear();return 1;
    case AWF_SHOWRESTMENU:
        /* ShowRestMenu on a bed (the bed's script, Bed_Standard): the rest window with that bed (REST-WAIT-59, aw_wait.c;
         * OpenMW OpShowRestMenu with sleepInBed); without a reference, the window as T opens it */
        AW_RestOpen((unsigned long)target_reference(instance,target));return 1;
    case AWF_GETPCSLEEP:
        /* GetPCSleep (OpenMW 0.51 miscextensions.cpp OpGetPcSleep: a whole number, 1 while the hours of a rest pass,
         * aw_wait.c AW_RestSleeping). GETPCSLEEP-NOT-CARRIED-OUT-67: written as a fraction before v0.0.67, so the
         * scripts' whole-number "GetPCSleep == 1" read 1065353216 and never held */
        result->i=AW_RestSleeping();return AW_MWVM_CALL_READ;
    case AWF_ENABLESTATSMENU:case AWF_ENABLEINVENTORYMENU:case AWF_ENABLEMAGICMENU:case AWF_ENABLEMAPMENU:{
        /* the census office's scripts turn the menus on (CENSUS-INTRO-SCRIPTS-62; OpenMW OpEnableWindow): saved */
        int menu=function==AWF_ENABLESTATSMENU?AW_MENU_STATS:function==AWF_ENABLEINVENTORYMENU?AW_MENU_INVENTORY:
                 function==AWF_ENABLEMAGICMENU?AW_MENU_MAGIC:AW_MENU_MAP,before=AW_StoryMenus();
        if(!AW_StoryMenuEnable(menu)){Con_DPrintf("MWScript: a menu switch not kept (named facts full)\n");return 0;}
        if(AW_StoryMenus()!=before)AW_MwvmStateChanged();
        return 1;}
    case AWF_ENABLERACEMENU:
        /* v0.0.63 (MWSCRIPT-GAPS-63; OpenMW OpShowDialogue GM_Race, CharGenRaceNPC): the race window (aw_opening.c) */
        if(!AW_OpeningScriptMenu(1))return 0;
        AW_MwvmStateChanged();return 1;
    case AWF_ENABLENAMEMENU:
        /* v0.0.63 (OpShowDialogue GM_Name, CharGenNameNPC): the name window (aw_intro.c) */
        if(!AW_IntroNamePrompt())return 0;
        AW_MwvmStateChanged();return 1;
    case AWF_ENABLEREST:{
        /* v0.0.63 (OpenMW OpEnableRest, CharGenBed): the rest allowed while the opening's restriction holds, saved
         * with the scripts' menus (aw_story.c AW_MENU_REST) */
        int before=AW_StoryMenus();
        if(!AW_StoryMenuEnable(AW_MENU_REST)){Con_DPrintf("MWScript: EnableRest not kept (named facts full)\n");return 0;}
        if(AW_StoryMenus()!=before)AW_MwvmStateChanged();
        return 1;}
    case AWF_ENABLECLASSMENU:case AWF_ENABLEBIRTHMENU:case AWF_ENABLESTATREVIEWMENU:
        /* the clerk's class, birth and review windows (CharGenClassNPC; OpenMW OpShowDialogue): aw_opening.c */
        if(!AW_OpeningScriptMenu(function==AWF_ENABLECLASSMENU?2:function==AWF_ENABLEBIRTHMENU?3:4))return 0;
        AW_MwvmStateChanged();return 1;
    case AWF_SHOWMAP:{
        /* ShowMap TEXT: the exterior cells whose name starts with TEXT become known on the map (OpenMW OpShowMap);
         * kept for the map's place markers (aw_worldui.c map_places_load, MAP-PLACES-SHOWN-UNVISITED-67) */
        const char *text=call_string(strings,nstrings,0);
        if(!text || !*text)return 0;
        if(!AW_RevealedAdd(text)){Con_DPrintf("MWScript: ShowMap %s not kept (the revealed places list is full)\n",text);return 0;}
        AW_MwvmStateChanged();return 1;}
    case AWF_CHOICE:case AWF_GOODBYE:
        /* Choice and Goodbye in a dialogue result script (OpenMW dialogueextensions.cpp OpChoice, OpGoodbye): the
         * dialogue window shows the choices (each text with its number) or ends the conversation with Goodbye alone;
         * outside a conversation they do nothing */
        if(!aw_dial_result_choice)return 0;
        if(function==AWF_GOODBYE){aw_dial_result_choice(NULL,0,NULL,0);return 1;}
        {const char *texts[24];int k,n=0;
         for(k=0;k<nstrings && k<24;k++)texts[n++]=call_string(strings,nstrings,k);
         aw_dial_result_choice(texts,n,numbers,count);}
        return 1;
    case AWF_ADDTOPIC:
        /* AddTopic (OpenMW dialogueextensions.cpp OpAddTopic: the topic joins the player's known list; the dialogue
         * window shows it, DIALOGUE-57): the compiler hands the topic's TOPC row as the number */
        if(count<1 || numbers[0].i<0 || numbers[0].i>=topic_rows || !known_topics)return 0;
        topic_know(numbers[0].i);topics_added++;
        return 1;
    case AWF_FORCEGREETING:{
        /* ForceGreeting (OpenMW dialogueextensions.cpp OpForceGreeting: the actor opens the dialogue with its
         * greeting, whatever the use key's talk rule says): script_greeting, below pc_hit. Nothing happens with no
         * actor or no player. */
        vec3_t at;int n=locate(instance,target,at),named=aw_event_dialogue!=NULL;
        /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: dbg events dialogue names this script as the window's opener */
        if(named){char who[96],how[128];script_who(instance,who,sizeof(who));
                  snprintf(how,sizeof(how),"a script's ForceGreeting from %s",who);AW_DialWindowOpenedBy(how);}
        /* DBG-VANISH-72: no one greets the vanished player (counted); the script goes on */
        if(!AW_Vanished(sv_player))script_greeting(n>0?edict_of(n):NULL);
        else greetings_vanished++;
        if(named)AW_DialWindowOpenedBy(NULL);
        return 1;}
    case AWF_AITRAVEL:{
        /* AITravel X Y Z [repeat] (OpenMW aiextensions.cpp OpAiTravel, aitravel.cpp): the actor walks to the point
         * (the original's coordinates) by the ambient tables' routes (aw_ambient.c AW_AmbientTravel); GetAIPackageDone
         * reads 1 when it arrived. Without the ambient tables in the build, or an actor not loaded: nothing, counted. */
        vec3_t at,local;edict_t *e;int n=locate(instance,target,at);float game[3];
        e=n>0?edict_of(n):NULL;
        if(count<3 || !e || e==sv_player || !aw_mwscript_travel){travels_refused++;return 1;}
        game[0]=numbers[0].f;game[1]=numbers[1].f;game[2]=numbers[2].f;
        if(!AW_SourceToWorld(sv.name,game,local)){   /* a room: a quarter scale plus its shift (as to_game_units) */
            int i;for(i=0;i<3;i++)local[i]=game[i]/4.0f+room_shift[i];
        }
        if(aw_mwscript_travel(e,local)){
            travels++;
            if(aw_mwscript_travel_by)travel_origin(e,instance);   /* its record's origin (diagnostics only) */
        }else travels_refused++;
        return 1;}
    case AWF_AIFOLLOW:{
        /* AIFollow TARGET DURATION X Y Z [reset] (OpenMW aiextensions.cpp OpAiFollow, aifollow.cpp): the actor follows
         * the target (the player, or an actor of this map by its id) by the ambient tables (AW_AmbientFollow) */
        const char *who=call_string(strings,nstrings,0);vec3_t at,local;edict_t *e,*t=NULL;int n=locate(instance,target,at),i;
        float game[3];
        e=n>0?edict_of(n):NULL;
        if(!who || count<4 || !e || e==sv_player || !aw_mwscript_follow){follows_refused++;return 1;}
        if(!Q_strcasecmp((char *)who,"player"))t=sv_player;
        else for(i=1;i<sv.num_edicts && !t;i++){
            edict_t *x=EDICT_NUM(i);eval_t *v;
            if(x->free || !(v=field_source(x)) || !v->string)continue;
            if(!Q_strcasecmp(pr_strings+v->string,(char *)who))t=x;
        }
        game[0]=numbers[1].f;game[1]=numbers[2].f;game[2]=numbers[3].f;
        if(game[0]!=0 || game[1]!=0 || game[2]!=0){
            if(!AW_SourceToWorld(sv.name,game,local))for(i=0;i<3;i++)local[i]=game[i]/4.0f+room_shift[i];
        }else local[0]=local[1]=local[2]=0;
        if(t && aw_mwscript_follow(e,t,numbers[0].f,local))follows++;else follows_refused++;
        return 1;}
    case AWF_POSITION:{
        /* Position X Y Z ZROT (OpenMW transformationextensions.cpp OpPosition): the player goes to the outdoor point
         * (the coordinate teleport, as PositionCell outdoors); any other object with an entity moves within the map it
         * is in. The rotation is not applied yet (the player keeps its view; an object its facing). */
        vec3_t at,local;int n=locate(instance,target,at),i;edict_t *e;float game[3];
        if(count<3){positions_refused++;return 1;}
        game[0]=numbers[0].f;game[1]=numbers[1].f;game[2]=numbers[2].f;
        if(target==AW_MWVM_PLAYER){
            if(AW_MapTeleportAt(game,1))positions++;else positions_refused++;
            return 1;
        }
        e=n>0?edict_of(n):NULL;
        if(!e || e->free || e==sv_player){positions_refused++;return 1;}
        if(!AW_SourceToWorld(sv.name,game,local))for(i=0;i<3;i++)local[i]=game[i]/4.0f+room_shift[i];
        VectorCopy(local,e->v.origin);SV_LinkEdict(e,false);pose_keep(e);positions++;
        return 1;}
    case AWF_POSITIONCELL:
        /* PositionCell of anything but the player (v0.0.62; see position_cell above) */
        return position_cell(instance,target,numbers,count);
    case AWF_PLACEATPC:case AWF_PLACEATME:case AWF_PLACEITEM:case AWF_PLACEITEMCELL:
        /* the placing family (v0.0.62, MWSCRIPT-PLACE-OBJECTS-62; see place_call above) */
        return place_call(instance,target,function,numbers,count);
    case AWF_AIFOLLOWCELL:case AWF_AIESCORT:case AWF_AIESCORTCELL:
        /* v0.0.62: see ai_package above */
        return ai_package(instance,target,function,numbers,count,strings,nstrings);
    case AWF_GETSTANDINGPC:{
        /* GetStandingPC (OpenMW miscextensions.cpp OpGetStandingPc, World::getPlayerStandingOn): 1 while the player
         * stands on the object. An object with an entity: Quake's ground entity. MWSCRIPT-ROTATE-NO-ENTITY-59 (v0.0.70):
         * CHIM scenery without one (the pressure plates, the plague rocks, Dagoth Ur's taunts, the trapped rugs) by its
         * own collision under the player's feet; before, 0 */
        vec3_t at;int n=locate(instance,target,at);edict_t *e=n>0?edict_of(n):NULL;
        result->i=e && sv_player && ((int)sv_player->v.flags&FL_ONGROUND) && PROG_TO_EDICT(sv_player->v.groundentity)==e;
        if(!e && sv_player && ((int)sv_player->v.flags&FL_ONGROUND))result->i=placement_touch(instance,target,sv_player,1);
        return AW_MWVM_CALL_READ;}
    case AWF_GETTARGET:{
        /* GetTarget ID (OpenMW aiextensions.cpp OpGetTarget: 1 when the actor's combat package targets ID): the
         * combat layer here fights the player only (aw_combat.c), so the answer is 1 for the player while the actor
         * is in a fight and alive, 0 for anyone else */
        const char *id=call_string(strings,nstrings,0);vec3_t at;edict_t *e,*t;int n=locate(instance,target,at),pl=0;
        e=n>0?edict_of(n):NULL;
        result->i=0;
        if(!id || !e || e==sv_player)return AW_MWVM_CALL_READ;
        /* COMBAT-ACTOR-VS-ACTOR-62 (v0.0.63): the actor's target, the player or another actor (by its record id) */
        t=AW_CombatTargetOf(e,&pl);
        if(!Q_strcasecmp((char *)id,"player"))result->i=pl;
        else if(t){eval_t *w=field_source(t);
                   result->i=w && w->string && !Q_strcasecmp(pr_strings+w->string,(char *)id);}
        return AW_MWVM_CALL_READ;}
    case AWF_ROTATE:{
        /* Rotate AXIS DEGREES-A-SECOND (OpenMW transformationextensions.cpp OpRotate: by that many degrees times the
         * frame's duration; the player only around z): on an object with an entity; the CHIM scenery without one
         * cannot turn yet. Quake's yaw turns the other way round from the original's z. */
        const char *axis=call_string(strings,nstrings,0);vec3_t at;edict_t *e;int n=locate(instance,target,at);
        float step=count>=1?numbers[0].f*(float)host_frametime:0;
        e=n>0?edict_of(n):NULL;
        if(axis && (!e || e->free)){
            /* WORLD-BUTTONS-62 part 2: a scripted mover placement (a crank, a bar door, a Dwemer door) turns about its
             * own axes. MWSCRIPT-ROTATE-NO-ENTITY-59 (v0.0.70): in OpenMW's object order (aw_move_rules.c
             * AW_MoveScriptObjectTurn: x is minus the roll, y minus the pitch; before, x went into the pitch and the bar
             * counter flap swung about its own y, across its hinge), and any placement of the loaded room or, outdoors,
             * of the streamed frame (the swinging signs and lanterns), adopted at its script's first call */
            float d[3]={0,0,0};int k=tolower((unsigned char)axis[0]);
            if(AW_MoveScriptObjectTurn((unsigned char)axis[0],step,d) &&
               AW_MoverTurn(mover_reference(instance,target),d)){mover_moves++;rotations++;return 1;}
            /* MWSCRIPT-ROTATE-PLACED-ITEM-72 (AZURA-RING-NOT-IN-WORLD-72): an item the placed list draws (aw_placed.c, no
             * entity, no room placement), as the Ring of Azura its ringAzuraScript turns Rotate Z 30 until it is used:
             * turned as an entity is, below; before, it counted a miss and stood still */
            d[0]=d[1]=d[2]=0;
            if(k=='z')d[1]=-step;else if(k=='x')d[0]=step;else if(k=='y')d[2]=step;
            if((k=='x' || k=='y' || k=='z') && AW_PlacedTurn(transform_reference(instance,target),d)){
                placed_turns++;rotations++;return 1;}
        }
        if(!axis || !e || e->free){rotations_missed++;return 1;}
        if(e==sv_player){
            /* the player turns about z only (OpRotate), and he sees it: his view turns (as SetAngle's) */
            sv_player->v.v_angle[1]-=step;sv_player->v.angles[1]=sv_player->v.v_angle[1];sv_player->v.fixangle=1;
            rotations++;return 1;
        }
        if(tolower((unsigned char)axis[0])=='z')e->v.angles[1]-=step;
        else if(tolower((unsigned char)axis[0])=='x')e->v.angles[0]+=step;
        else if(tolower((unsigned char)axis[0])=='y')e->v.angles[2]+=step;
        pose_keep(e);rotations++;return 1;}
    case AWF_GETEFFECT:{
        /* GetEffect (OpenMW 0.53 miscextensions.cpp OpGetEffect: the actor's magic effects, getMagicEffects, hold that
         * kind above 0): on any actor, its active effects (aw_effects.c) and, MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68,
         * the always-active spells of its list (an ability, a disease, a blight or a curse: aw_spellstore.h), kept per
         * actor so a script asking every frame reads no disk (passive_of). Before v0.0.70 only the player's active
         * effects counted: an actor's read 0, and so did the player's race abilities and diseases. */
        edict_t *e;aw_actor_t *a;uint32_t owner;
        result->i=0;
        if(count<1)return AW_MWVM_CALL_READ;
        if(target==AW_MWVM_PLAYER){a=player_record();owner=AW_ACTOR_PLAYER_REF;}
        else if((a=actor_of(instance,target,&e))!=NULL)owner=a->reference;
        else return AW_MWVM_CALL_READ;
        result->i=AW_EffectsHasOn(owner,numbers[0].i) || (a && passive_of(a,owner,numbers[0].i)>0);
        return AW_MWVM_CALL_READ;}
    case AWF_PLAYBINK:
        /* PlayBink FILE SKIP (OpenMW 0.51 miscextensions.cpp OpPlayBink, WindowManager::playVideo: the video plays over
         * the game, then the game goes on; a video that cannot be played is skipped): the converted video of that
         * catalogue name plays as the debug video does, and the scene goes on after it (aw_movie.c AW_MovieScript);
         * a build without it says so once and the script goes on. SKIP (the second argument, "Sl" as OpenMW's
         * extensions0.cpp registers it): 0 = it plays to its end, no key skips it, as OpPlayBink's allowSkipping
         * (MWSCRIPT-PLAYBINK-SKIP-FLAG-68); absent: skippable, as before. */
        if(AW_MovieScript(call_string(strings,nstrings,0),count>=1?numbers[0].i!=0:1))binks++;else binks_missed++;
        return 1;
    case AWF_BECOMEWEREWOLF:case AWF_UNDOWEREWOLF:case AWF_ISWEREWOLF:{
        int set=function==AWF_BECOMEWEREWOLF,i;
        if(set)claw_global_find();   /* NPC-WEREWOLF-FIGHTS-ARMED-68: the claws' global found now, not in a fight's frame */
        if(target!=AW_MWVM_PLAYER){
            vec3_t at;int n=locate(instance,target,at);uint32_t ref=n>0?ref_of_edict(edict_of(n)):0;
            if(!ref)ref=target_reference(instance,target);
            i=were_npc_find(ref);
            if(function==AWF_ISWEREWOLF){result->i=i>=0;return AW_MWVM_CALL_READ;}
            if(!ref)return 1;
            /* NPC-WEREWOLF-NO-MODEL-66: the mark is what draws it as the werewolf (aw_view.c) and empties its hands
             * (aw_items.c), as the original's setWerewolf on any actor (mechanicsmanagerimp.cpp 1880-1908) */
            were_npc_set(ref,set);
            were_calls++;return 1;
        }
        if(function==AWF_ISWEREWOLF){result->i=were.player;return AW_MWVM_CALL_READ;}
        /* WEREWOLF-BODY-63 (v0.0.68): the one change of every route, the original's whole setWerewolf (player.cpp
         * setWerewolfStats / restoreStats for the stats, inventorystore.cpp unequipAll, the werewolf robe) */
        were_player_change(set,numbers,count);
        return 1;}
    case AWF_SETWEREWOLFACROBATICS:{
        /* mechanicsmanagerimp.cpp applyWerewolfAcrobatics: Acrobatics to fWerewolfAcrobatics (the compiler's number) */
        aw_actor_t *p=target==AW_MWVM_PLAYER?player_record():NULL;
        if(!p || count<1)return 1;
        p->skill_base[20]=(short)numbers[0].i;player_store(p);were_calls++;AW_MwvmStateChanged();return 1;}
    case AWF_GETWEREWOLFKILLS:
        /* OpenMW OpGetWerewolfKills: the player's count, whoever asks */
        result->i=were.kills;return AW_MWVM_CALL_READ;
    case AWF_SETSCALE:case AWF_MODSCALE:case AWF_GETSCALE:{
        /* SetScale / ModScale / GetScale (v0.0.63, MWSCRIPT-GAPS-63; OpenMW transformationextensions.cpp OpSetScale,
         * OpModScale, OpGetScale, World::scaleObject): the object's drawn size, the edict's aw_scale (the client draws
         * it, AWU_SCALE); an object without an entity is not scaled (counted). Not kept past the map: a room or area
         * load builds its objects at the game data's size again */
        vec3_t at;int n=locate(instance,target,at);edict_t *e=n>0?edict_of(n):NULL;eval_t *v=e?GetEdictFieldValue(e,"aw_scale"):NULL;
        float now=v && v->_float>0?v->_float:1;
        if(function==AWF_GETSCALE){result->f=now;return AW_MWVM_CALL_READ;}
        if(!v || count<1){transforms_missed++;return 1;}
        now=function==AWF_SETSCALE?numbers[0].f:now+numbers[0].f;
        if(!(now>0))now=0.01f;
        /* CREATURE-SCALE-NOT-HELD-66: an actor's collision top and own box follow (World::scaleObject updates the
         * physics' scale too, physicssystem.cpp updateScale); a creature keeps its record's own scale times the new one */
        if(v->_float!=now){v->_float=now;AW_ActorClipSet(e);SV_LinkEdict(e,false);AW_MwvmStateChanged();}   /* GetScale wakes with it */
        pose_keep(e);transforms++;return 1;}
    case AWF_GETPCTRAVELING:
        /* OpenMW miscextensions.cpp OpGetPcTraveling, World::isPlayerTraveling: 1 only inside the travel's own
         * teleport step, which no script frame sees here (a travel is one step): 0 */
        result->i=0;return AW_MWVM_CALL_READ;
    case AWF_GETSPELLEFFECTS:{
        /* GetSpellEffects SPELL (v0.0.63, MWSCRIPT-GAPS-63; OpenMW miscextensions.cpp OpGetSpellEffects,
         * ActiveSpells::isSpellActive): 1 while an effect of the spell (the compiler's ASPT row) is active on the actor */
        aw_effect_info_t fx;edict_t *e;aw_actor_t *a;uint32_t owner;int k;
        result->i=0;
        if(count<1)return AW_MWVM_CALL_READ;
        if(target==AW_MWVM_PLAYER){a=AW_MwscriptActors()?player_record():NULL;owner=AW_ACTOR_PLAYER_REF;}
        else if((a=actor_of(instance,target,&e))!=NULL)owner=a->reference;
        else return AW_MWVM_CALL_READ;
        for(k=0;AW_EffectsNext(&k,&fx);)
            if(fx.owner==owner && fx.source==numbers[0].i){result->i=1;break;}
        /* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68: an ability, disease, blight or curse of the actor's list is always
         * active (OpenMW activespells.cpp update keeps it so), whether it acts once or each second */
        if(!result->i && a && AW_SpellStoreActive(a,numbers[0].i))result->i=1;
        return AW_MWVM_CALL_READ;}
    case AWF_GETATTACKED:{
        vec3_t at;int n=locate(instance,target,at);edict_t *e=n>0?edict_of(n):NULL;
        result->i=e && e!=sv_player && attacked_now(e);return AW_MWVM_CALL_READ;}
    case AWF_EXPLODESPELL:{
        /* ExplodeSpell SPELL (v0.0.63, MWSCRIPT-GAPS-63; OpenMW miscextensions.cpp OpExplodeSpell): the compiler hands
         * the spell's ASPT row; the object casts it on itself, its effects' areas reach the actors around it (aw_cast.c
         * AW_CastExplode) */
        /* MWSCRIPT-CAST-PARTIAL-68 (v0.0.70; OpenMW 0.53 OpExplodeSpell 1310-1349): the player selects the spell
         * (1328-1332), an actor casts it at itself (AiCast with itself as the target: its Self effects), an object
         * explodes it where it stands and sends its Target effects as a bolt along its facing (AW_CastExplodeFrom) */
        vec3_t at;int n=locate(instance,target,at);edict_t *e=n>0?edict_of(n):NULL;
        if(count<1){explodes_missed++;return 1;}
        if(target==AW_MWVM_PLAYER || (e && e==sv_player)){AW_CastSelect(0,numbers[0].i);explodes++;return 1;}
        if(e && !e->free && AW_MwscriptActorOf(e,NULL)){
            if(AW_CastScripted(e,e,numbers[0].i)<0){explodes_missed++;return 1;}
            AW_AnimPickCast(e,AW_PR_TOUCH);explodes++;return 1;
        }
        if(n<0 || AW_CastExplodeFrom(e,at,numbers[0].i)<0){explodes_missed++;return 1;}
        explodes++;return 1;}
    case AWF_CAST:{
        /* Cast SPELL TARGET (OpenMW apps/openmw/mwscript/miscextensions.cpp OpCast; the cures' effects from
         * mwmechanics/spelleffects.cpp CureCommonDisease / CureBlightDisease / CurePoison): v0.0.57 carries out the
         * cures on the player, the caster plays its cast (aw_animkit.c); every other spell waits for the spell
         * effects (SPELL-EFFECTS-57) and stays "not yet". Cure Poison: no poison state exists yet, so it changes
         * nothing (said so in docs/MWSCRIPT_BYTECODE.md). */
        const char *spell=call_string(strings,nstrings,0),*who=call_string(strings,nstrings,1);char s[64];int k,type;
        vec3_t at;edict_t *caster;int n;
        if(count>=2){
            /* v0.0.64 (MWSCRIPT-GAPS-63), v0.0.70 (MWSCRIPT-CAST-PARTIAL-68; OpenMW 0.53 miscextensions.cpp OpCast
             * 1260-1307): the spell (its ASPT row) on the target (its object row; the player: the compiler's NONE,
             * the console's AW_MWVM_PLAYER), always succeeding. The player as the caster selects the spell (1281-1285);
             * an actor casts it (AiCast: Self on itself, Touch within reach, Target as a bolt); an object lands its
             * Touch effects on the target and sends its Target ones as a bolt (aw_cast.c AW_CastScripted). Before
             * v0.0.70 a Cast at the player went through the SPFX table (below) and every caster landed all at once. */
            int to=numbers[1].i==AWM_NONE?AW_MWVM_PLAYER:numbers[1].i;vec3_t tat;int tn;edict_t *t;
            n=locate(instance,target,at);caster=n>0?edict_of(n):NULL;
            if(target==AW_MWVM_PLAYER || (caster && caster==sv_player)){
                AW_CastSelect(0,numbers[0].i);casts_on++;return 1;}
            tn=locate(instance,to,tat);t=tn>0?edict_of(tn):NULL;
            if(to==AW_MWVM_PLAYER)t=sv_player;
            if(!t || t->free)t=named_actor(who);   /* an id placed more than once, or made by a script: by its id */
            if(!t || t->free){casts_missed++;return 1;}
            if(AW_CastScripted(caster,t==sv_player?NULL:t,numbers[0].i)<0){casts_missed++;return 1;}
            if(caster && caster!=sv_player && AW_MwscriptActorOf(caster,NULL))AW_AnimPickCast(caster,AW_PR_TOUCH);
            casts_on++;return 1;
        }
        if(count>=1){
            /* SPELL-EFFECTS-57, the first slice: the compiler handed the spell's SPFX row (every effect a Fortify,
             * Drain, Damage or Restore of a stat); each lands on the player with its magnitude rolled once */
            if(!land_spfx(numbers[0].i))return 0;
            n=locate(instance,target,at);caster=n>0?edict_of(n):NULL;
            if(caster && caster!=sv_player)AW_AnimPickCast(caster,AW_PR_TOUCH);
            return 1;
        }
        if(!spell || !who || Q_strcasecmp((char *)who,"player"))return 0;
        for(k=0;spell[k] && k<63;k++)s[k]=(char)tolower((unsigned char)spell[k]);
        s[k]=0;
        if(strstr(s,"cure common disease"))type=3;
        else if(strstr(s,"cure blight disease"))type=2;
        else if(strstr(s,"cure poison"))type=0;
        else return 0;
        if(type){aw_actor_t *p=player_record();if(p && AW_SpellStoreRemoveType(p,type)>0){player_store(p);AW_MwvmStateChanged();}}
        n=locate(instance,target,at);caster=n>0?edict_of(n):NULL;
        if(caster && caster!=sv_player)AW_AnimPickCast(caster,AW_PR_TOUCH);
        cures++;return 1;}
    case AWF_PLAYGROUP:case AWF_LOOPGROUP:{
        /* PlayGroup group [flags] / LoopGroup group count [flags] (aw_animkit.c AW_AnimPickScripted, OpenMW's
         * animationextensions.cpp): on a skeletal actor whose map is loaded; else nothing happens, counted */
        const char *group=call_string(strings,nstrings,0);vec3_t at;edict_t *e;int n=locate(instance,target,at);
        int group_loops=function==AWF_LOOPGROUP && count>0?numbers[0].i:0;
        int group_mode=function==AWF_LOOPGROUP?(count>1?numbers[1].i:0):(count>0?numbers[0].i:0);
        e=n>0?edict_of(n):NULL;
        if(group && e && !e->free && e!=sv_player && AW_AnimPickScripted(e,group,group_loops))anim_plays++;
        /* ENDGAME-CHAMBER-COLLAPSE-63: an animated object of the loaded CHIM room (its parts and tracks, the room's track
         * file: Akulakhan and the rope bridge in Akulakhan's Chamber) plays its movers and their sound keys
         * (aw_trackplay.c) */
        else if(group && (!e || e->free) && target!=AW_MWVM_PLAYER && function==AWF_PLAYGROUP &&
                AW_TrackPlay(transform_reference(instance,target),group))track_plays++;
        else if(group && (!e || e->free) && target!=AW_MWVM_PLAYER &&
                AW_ObjPosePlay(transform_reference(instance,target),group,group_loops,group_mode))pose_plays++;
        /* MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68: a placed object without an entity (a CHIM room's placement: the Halls of
         * Penumbra's ice wall, the Clockwork City's lever doors) takes the group's end pose when it has played
         * (aw_objpose.c, the store's pose table) */
        else anim_misses++;
        return 1;}
    case AWF_GETRACE:{
        const char *race=call_string(strings,nstrings,0);edict_t *e;aw_actor_t *a;aw_actor_base_t b;
        standing_calls++;result->i=0;
        if(!race)return AW_MWVM_CALL_READ;
        if(target==AW_MWVM_PLAYER){
            if(aw_character.valid && aw_character.race>=0 && aw_character.race<aw_race_count)
                result->i=same_id(aw_races[aw_character.race].id,race);
            return AW_MWVM_CALL_READ;
        }
        if((a=actor_of(instance,target,&e)) && AW_ActorBase(a->base,&b) && b.kind==0 && b.race!=AW_ACTOR_NONE &&
           read_string(b.race,own,sizeof(own)))result->i=same_id(own,race);
        return AW_MWVM_CALL_READ;}
    }
    return 0;
}

static const aw_mwvm_host_t host={host_sound,host_sound_playing,host_say,host_say_done,host_music,host_distance,
    host_menu_mode,host_query,host_journal_get,host_journal_set,host_notyet,host_warn,host_object,host_message,
    host_button,host_actor,host_item,host_spell,host_combat,host_dead_count,host_wander,host_call,host_player_cell,
    host_position,host_player_move,host_ai_package,host_full};

/* The dialogue conditions' live state (aw_glut.h aw_glut_live, DIALOGUE-57): what the scripts keep, read by name.
 * RankRequirement reads the factions' rank requirements from the dialogue table (aw_dialwin.c, FACTION-RANK-58). */
static int live_journal(const char *quest,long *out){
    int i,n=AW_MwvmTopicCount();long best=AW_StateGet(&aw_state,AW_JOURNAL,(char *)quest);
    for(i=0;topic_values && topic_names && i<n;i++)
        if(topic_values[i]>best && same_id(topic_names+topic_offsets[i],quest))best=topic_values[i];
    *out=best;return 1;
}
static int live_dead(const char *actor,long *out){
    int row;
    if(!AW_MwscriptActors() || (row=AW_ActorFind(actor))<0){*out=0;return 1;}   /* an id no actor has: 0 dead */
    *out=AW_ActorDeadCount(row);return 1;
}
static int live_item(const char *item,long *out){*out=AW_StateGet(&aw_state,AW_ITEM,(char *)item);return 1;}
static int live_rank(const char *faction,long *out){*out=AW_StandingRank(faction);return 1;}
/* SameSex, SameRace and ShouldAttack (aw_dial.c AW_DialPairFunction): the speaker's record (an NPC) against the
 * player's sheet; ShouldAttack is the speaker's Fight rating toward the player with the condition's disposition (the
 * conversation's derived one), as the world's aggro works it out (aw_ambient.c). 0 when the speaker is not known. */
static int speaker_pair(const aw_glut_cond_t *c,unsigned fn,long *out){
    aw_dial_pair_t p;edict_t *e,*player;eval_t *v,*r;int row;aw_actor_base_t b;aw_actor_t *a;char race[64];
    memset(&p,0,sizeof(p));p.fight_rating=-1;
    if(!aw_character.valid || c->speaker<=0 || c->speaker>=sv.num_edicts || !AW_MwscriptActors())return 0;
    e=EDICT_NUM(c->speaker);
    if(e->free || !(v=field_source(e)) || !v->string || (row=AW_ActorFind(pr_strings+v->string))<0 ||
       !AW_ActorBase(row,&b) || b.kind!=0)return 0;
    p.known=1;p.player_female=aw_character.female!=0;p.speaker_female=(b.flags&AWR_FEMALE)!=0;
    if(aw_character.race>=0 && aw_character.race<aw_race_count)p.player_race=aw_races[aw_character.race].id;
    if(b.race!=AW_ACTOR_NONE && read_string(b.race,race,sizeof(race)))p.speaker_race=race;
    if(fn==AW_DIAL_FN_SHOULD_ATTACK && AW_CombatAiLoaded() && svs.maxclients>0 && (player=svs.clients[0].edict)!=NULL){
        vec3_t d;int fight=b.fight,mod[2],fx=0;
        r=field_ref(e);
        if(r && (a=AW_ActorGet((uint32_t)r->_float,row,0))!=NULL){
            /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72: getFightTerm's Fight, with the Frenzy and Calm on it now */
            fx=ai_effects_of(a,mod);fight=AW_CombatAiSetting((int)AW_ActorStat(a,AWA_FIGHT),mod[0],1);
        }
        VectorSubtract(e->v.origin,player->v.origin,d);
        /* ShouldAttack is isAggressive: the werewolf's Fight in it (WEREWOLF-FORM-NO-REACTION-71); never under its own
         * kind's Calm (isAggressionCapable, MAGIC-FIGHT-FLEE-EFFECTS-NONE-72) */
        p.fight_rating=fx&AW_AI_FX_CALM?0:
                       AW_CombatFightRating(&aw_combat_ai,fight,c->disposition,(float)Length(d)/AW_MOVE_UNIT_SCALE)+
                       AW_CombatWerewolfFightAdd(1);
    }
    return AW_DialPairFunction(&p,fn,out);
}
/* DIALOGUE-CONDITIONS-PARTIAL-67: the player's diseases, the value worn, Corprus and vampirism read the live game, as
 * OpenMW 0.51 filter.cpp reads them: PcCommonDisease and PcBlightDisease a common (ASPT 3) or a blight (ASPT 2) disease
 * among the player's spells (Spells::hasCommonDisease, hasBlightDisease); PcClothingModifier the summed value of what
 * the player wears in the slots 0..15 (everything but the hands and the ammunition); PcCorprus and PcVampire a Corprus
 * (132) or Vampirism (133) magnitude among the player's effects, the active ones and the always-active spells of the
 * list (getMagicEffects). The spell list and the item records partly live on disk, so each answer is kept with what it
 * depends on (the player's record, its spell changes, the pool's epoch; the worn ids): a file is read once after a
 * change, never for every condition. Attacked reads the speaker's attacked flag, the one GetAttacked reads
 * (attacked_now). Before v0.0.67-dev3 these six read their start-of-game value. */
static struct {const aw_actor_t *who;uint16_t base;unsigned long epoch,print;int valid,common,blight;} disease_memo;
static struct {uint32_t worn[AW_SLOT_BELT+1];long value;int valid;} worn_memo;
static unsigned long spell_print(const aw_actor_t *a){
    unsigned long f=a->nspells;int i;
    for(i=0;i<a->nspells;i++)f=f*31u+(unsigned long)a->spells[i].spell*2u+(a->spells[i].change>0);
    return f;
}
static int player_disease(int type){
    aw_actor_t *p;unsigned long epoch,print;
    if(!AW_MwscriptActors() || (p=AW_ActorPlayer())==NULL)return 0;
    epoch=AW_ActorStateEpoch()+creation_generation;print=spell_print(p);
    if(!disease_memo.valid || disease_memo.who!=p || disease_memo.base!=p->base || disease_memo.epoch!=epoch ||
       disease_memo.print!=print){
        disease_memo.common=AW_ActorHasSpellType(p,3)!=0;disease_memo.blight=AW_ActorHasSpellType(p,2)!=0;
        disease_memo.who=p;disease_memo.base=p->base;disease_memo.epoch=epoch;disease_memo.print=print;disease_memo.valid=1;
    }
    return type==3?disease_memo.common:disease_memo.blight;
}
static long player_worn_value(void){
    uint32_t worn[AW_SLOT_BELT+1];int slot;aw_inventory_item_t it;long value=0;
    for(slot=0;slot<=AW_SLOT_BELT;slot++){
        const char *id=aw_state.inventory.equipped[slot];
        worn[slot]=id[0] && AW_StateGet(&aw_state,AW_ITEM,id)>0?AW_LedgerNameHash(id)|1u:0;
    }
    if(worn_memo.valid && !memcmp(worn_memo.worn,worn,sizeof(worn)))return worn_memo.value;
    for(slot=0;slot<=AW_SLOT_BELT;slot++)if(worn[slot] && AW_InventoryEquippedItem(slot,&it))value+=it.value;
    memcpy(worn_memo.worn,worn,sizeof(worn));worn_memo.value=value;worn_memo.valid=1;
    return value;
}
static int player_has_effect(int effect){
    return AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,effect,AW_EFFECT_NO_ARG)+
           passive_of(player_record(),AW_ACTOR_PLAYER_REF,effect)!=0;
}
/* COMBAT-BLOW-PASSES-NO-DISEASE-69 (aw_combat.c aw_combat_disease_contact; aw_cast.h AW_CastDiseaseThreshold; OpenMW 0.53
 * mwmechanics/disease.hpp diseaseContact, written independently): a blow of CARRIER that got past the hit chance on
 * VICTIM (the player or an actor) passes on each of the carrier's diseases the victim does not have when a roll of
 * 0..9999 is below the threshold: fDiseaseXferChance (the image's levelling settings when they carry it, else
 * Morrowind.esm's 2.5) and the victim's Resist and Weakness to the disease's kind (its active effects and its
 * always-active spells, effect_magnitude_of). A caught disease joins the victim's list as AddSpell does
 * (AW_SpellStoreAdd: it acts at once, and the player's goes back to the sheet); the player reads the game's line
 * (sMagicContractDisease, the image's when it carries it, else Morrowind.esm's "You have contracted %s"). The player is
 * never a carrier. The carrier's list lives partly on disk, so its diseases are kept per carrier, with what they depend
 * on (its reference and base, its spell changes, the pool's epoch; as player_disease keeps the player's): once a
 * carrier's list is known its blows read no file, and one without a disease costs a compare a blow. Not carried out:
 * the looping particles on the one who caught it (applyLoopingParticles), and the contact when the player opens a
 * body (OpenMW 0.53 mwworld/actionopen.cpp 28). */
extern void (*aw_combat_disease_contact)(struct edict_s *victim,struct edict_s *carrier);   /* aw_combat.c (a hook kept out of aw_combat.h) */
#define DISEASE_CARRIERS 16
#define DISEASE_KINDS 8
static struct {
    uint32_t ref;uint16_t base;unsigned long epoch,print;unsigned char used,n;
    int16_t spell[DISEASE_KINDS];unsigned char resist[DISEASE_KINDS],weakness[DISEASE_KINDS];
} disease_kept[DISEASE_CARRIERS];
static int disease_next;
static float disease_xfer=-1;
static int carrier_diseases(const aw_actor_t *c,uint32_t ref){
    unsigned long epoch=AW_ActorStateEpoch(),print=spell_print(c);int i,k,j,n,held[64],type,r,w;
    aw_spell_effect_t fx[AW_MADE_EFFECTS];
    for(i=0;i<DISEASE_CARRIERS;i++)
        if(disease_kept[i].used && disease_kept[i].ref==ref && disease_kept[i].base==c->base &&
           disease_kept[i].epoch==epoch && disease_kept[i].print==print)return i;
    /* the carrier's own entry again when its list changed, else the next one in turn */
    for(i=0;i<DISEASE_CARRIERS && !(disease_kept[i].used && disease_kept[i].ref==ref);i++){}
    if(i==DISEASE_CARRIERS){i=disease_next;disease_next=(disease_next+1)%DISEASE_CARRIERS;}
    disease_kept[i].used=1;disease_kept[i].ref=ref;disease_kept[i].base=c->base;disease_kept[i].epoch=epoch;
    disease_kept[i].print=print;disease_kept[i].n=0;disease_lists++;
    n=AW_ActorSpells(c,held,64);
    for(k=0;k<n && disease_kept[i].n<DISEASE_KINDS;k++){
        int corprus=0,m=AW_ActorSpellEffects(held[k],fx,AW_MADE_EFFECTS);
        for(j=0;j<m;j++)if(fx[j].effect==AW_EFFECT_CORPRUS)corprus=1;   /* Spells::hasCorprusEffect, before the type */
        type=-1;AW_ActorSpellInfo(held[k],&type,NULL,0,NULL);
        if(!AW_CastDiseaseEffects(type,corprus,&r,&w))continue;          /* no disease: it never passes on */
        j=disease_kept[i].n++;
        disease_kept[i].spell[j]=(int16_t)held[k];
        disease_kept[i].resist[j]=(unsigned char)r;disease_kept[i].weakness[j]=(unsigned char)w;
    }
    return i;
}
static void disease_contact(edict_t *victim,edict_t *carrier){
    aw_actor_t *c,*v;uint32_t ref;int i,k;
    if(!victim || !carrier || carrier==sv_player || victim==carrier || !AW_MwscriptActors())return;
    if(!(ref=ref_of_edict(carrier)) || !(c=record_of_edict(carrier)))return;
    k=carrier_diseases(c,ref);
    if(!disease_kept[k].n)return;
    if(!(v=victim==sv_player?player_record():record_of_edict(victim)))return;
    if(disease_xfer<0 && !AW_LevelupGameValue("fDiseaseXferChance",&disease_xfer))disease_xfer=AW_DISEASE_XFER_CHANCE;
    for(i=0;i<disease_kept[k].n;i++){
        int spell=disease_kept[k].spell[i],x;
        if(AW_ActorHasSpell(v,spell))continue;
        x=AW_CastDiseaseThreshold(disease_xfer,effect_magnitude_of(victim,disease_kept[k].resist[i]),
                                  effect_magnitude_of(victim,disease_kept[k].weakness[i]));
        disease_rolls++;
        if(AW_Roll(10000)>=x || !AW_SpellStoreAdd(v,spell))continue;   /* Misc::Rng::rollDice(10000) < x */
        diseases_caught++;
        if(v->reference==AW_ACTOR_PLAYER_REF){
            char form[128],name[64],line[192],*at;
            player_store(v);
            AW_ActorSpellInfo(spell,NULL,name,sizeof(name),NULL);
            if(!AW_LevelupGameText("sMagicContractDisease",form,sizeof(form)) || !form[0])
                Q_strcpy_bounded(form,"You have contracted %s",sizeof(form));
            if((at=strstr(form,"%s"))!=NULL){*at=0;Q_snprintf(line,sizeof(line),"%s%s%s",form,name,at+2);}
            else Q_strcpy_bounded(line,form,sizeof(line));
            AW_MsgBoxShow(line,NULL,0);
        }else fx_edict_keep(v->reference,victim);   /* its per-second effects tick while its edict is loaded */
        AW_MwvmStateChanged();
    }
}
static float player_attribute(int i);   /* the player's modified attribute (below, DISPOSITION-PRICES-BASE-PERSONALITY-75) */
static int combat_noticed(edict_t *victim);   /* the awareness check of the player by VICTIM (below) */
/* SCVR function numbers (mwad.dialogue FUNCTIONS): the player's standing and the character's stats */
static int live_function(const aw_glut_cond_t *c,unsigned fn,long *out){
    if(fn==44 || fn==45 || fn==71)return speaker_pair(c,fn,out);        /* SameSex, SameRace, ShouldAttack */
    if(fn==48){                                                           /* Detected: the speaker notices the player */
        /* DIALOGUE-CONDITIONS-PARTIAL-67: OpenMW mwdialogue/filter.cpp 661-663 asks awarenessCheck(player, speaker)
         * (mechanicsmanagerimp.cpp 1603-1674; read, not copied): the awareness check alone, no sight test, the
         * speaker the observer, its Sneak, Agility, Luck, Blind and fatigue from its live record against the
         * player's sneaking, Chameleon, Invisibility and fatigue, with the observer's kept roll (combat_noticed,
         * aw_crime.c AW_CrimeNotices). Before, the start value (noticed), so a sneaking player the speaker does not
         * notice was never asked "Who's there?" (Greeting 1, Detected == 0, Morrowind.esm). No speaker: noticed. */
        edict_t *e=c->speaker>0 && c->speaker<sv.num_edicts?EDICT_NUM(c->speaker):NULL;
        *out=e && !e->free?combat_noticed(e):1;return 1;}
    if(fn==40 || fn==41){*out=player_disease(fn==40?3:2);return 1;}      /* PcCommonDisease, PcBlightDisease */
    if(fn==42){*out=player_worn_value();return 1;}                        /* PcClothingModifier */
    if(fn==58 || fn==60){*out=player_has_effect(fn==58?132:133);return 1;} /* PcCorprus, PcVampire */
    if(fn==62){                                                           /* Attacked: the speaker's, as GetAttacked */
        *out=c->speaker>0 && c->speaker<sv.num_edicts && attacked_now(EDICT_NUM(c->speaker));return 1;}
    if(fn==5){*out=AW_StandingReputation();return 1;}                      /* PcReputation */
    if(fn==43){*out=AW_StandingCrime();return 1;}                          /* PcCrimeLevel */
    if(fn==49){                                                            /* Alarmed (CRIME-59): the speaker's mark */
        edict_t *e=c->speaker>0 && c->speaker<sv.num_edicts?EDICT_NUM(c->speaker):NULL;eval_t *r=e?field_ref(e):NULL;
        *out=r && r->_float>0 && AW_CrimeAlarmed((unsigned long)r->_float);return 1;}
    if(fn==39){*out=c->faction?AW_StandingExpelled(c->faction):0;return 1;} /* PcExpelled (the speaker's faction) */
    if(fn==46){*out=c->faction && AW_StandingRank(c->faction)>=0;return 1;} /* SameFaction */
    if(fn==2){                                                             /* RankRequirement (the speaker's faction) */
        /* the base attributes and, MAGIC-STAT-EFFECTS-IN-RULES-72, the base skills, as OpenMW's
         * hasFactionRankSkillRequirements (filter.cpp 699-700) and NpcStats::hasSkillsForRank (npcstats.cpp 352) */
        short base_skills[27];int k;
        for(k=0;k<27;k++)base_skills[k]=(short)AW_CHARACTER_SKILL_BASE(&aw_character,k);
        *out=c->faction && aw_character.valid?AW_DialWindowRankRequirement(c->faction,AW_StandingRank(c->faction),
            aw_character.attributes,base_skills,AW_StandingFactionReputation(c->faction)):0;
        return 1;}
    if(!aw_character.valid)return 0;
    if(fn==6){*out=aw_character.level;return 1;}                           /* PcLevel */
    if(fn==38){*out=aw_character.female?1:0;return 1;}                      /* PcGender: 1 female (OpenMW) */
    /* DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75: the modified attribute, as OpenMW 0.53 mwdialogue/filter.cpp 393-404
     * reads it (getModified): a Fortify or Drain Attribute and a birthsign's ability count; the skills below are the
     * modified values (filter.cpp 405-435 getModified; aw_character.h skill_mod) */
    if(fn==10){*out=(long)player_attribute(0);return 1;}                    /* PcStrength */
    if(fn>=51 && fn<=57){*out=(long)player_attribute((int)fn-50);return 1;} /* PcIntelligence .. PcLuck */
    if(fn>=11 && fn<=37){*out=aw_character.skills[fn-11];return 1;}        /* PcBlock .. PcHandToHand */
    return 0;
}
/* the speaker's script local: its attached instance's slot; else its parked locals, where a dialogue result run
 * without an attached instance keeps them (AW_MwvmRunDialogue: "set state to -1" in Sellus Gravius's Greeting 1 while
 * his script is not attached; CENSUS-INTRO-SCRIPTS-62); neither: 0, OpenMW's empty locals */
static int live_local(const aw_glut_cond_t *c,int slot,int is_float,float *out){
    int k,n=AW_MwvmInstanceCount(),script;aw_mwvm_instance_t *in;aw_mwcell_t v;eval_t *ref;
    *out=0;
    for(k=0;c->speaker>0 && k<n;k++)
        if((in=AW_MwvmInstance(k))!=NULL && (in->flags&AWI_USED) && in->entity==c->speaker){
            v=AW_MwvmLocal(k,slot);*out=is_float?v.f:(float)v.i;return 1;}
    if(c->speaker>0 && c->speaker<sv.num_edicts && (ref=GetEdictFieldValue(EDICT_NUM(c->speaker),"aw_ref"))!=NULL &&
       ref->_float>0 && AW_MwvmLocalGet((uint32_t)ref->_float,slot,&script,&v))
        *out=is_float?v.f:(float)v.i;
    return 1;
}
/* a global by name: the globals' names read once (global_names_load, above). DIALOGUE-GLOBAL-NAMES-CLASH-59: this
 * had its own "static char *global_names" at file scope, which C makes the SAME variable as the one above, with
 * another layout (32 bytes per row against packed names): whichever read first, the other read wrong names. */
static int live_global(const char *name,float *out){
    int g,type=0;
    if(!AW_MwvmLoaded())return 0;
    global_names_load();
    for(g=0;global_names && global_offsets && g<global_count;g++)
        if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],name)){
            AW_MwvmGlobalName(g,&type);
            *out=type==2?AW_MwvmGlobalFloat(g):(float)AW_MwvmGlobalInt(g);return 1;}
    return 0;
}
/* OWNED-FACTION-RANK-GLOBAL-IGNORED-67 (aw_crime.c owner_holds: a placement's freeing global, a rented room's): the
 * script global NAME as an integer, as OpenMW's getGlobalInt reads it (a float global cut toward 0); 0 when the scripts
 * are off or name no such global. The names as live_global reads them (global_names_load, once). */
int AW_MwscriptGlobalNamed(const char *name,int32_t *value);
int AW_MwscriptGlobalNamed(const char *name,int32_t *value){
    int g,type=0;float f;
    if(!name || !name[0] || !value || !AW_MwvmLoaded())return 0;
    global_names_load();
    for(g=0;global_names && global_offsets && g<global_count;g++)
        if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],name)){
            AW_MwvmGlobalName(g,&type);
            if(type!=2){*value=AW_MwvmGlobalInt(g);return 1;}
            f=AW_MwvmGlobalFloat(g);
            *value=!(f>-2147483520.0f && f<2147483520.0f)?(f>0?2147483647:(int32_t)-2147483647):(int32_t)f;
            return 1;
        }
    return 0;
}
/* The disposition's facts of a speaker (aw_dial.h aw_dial_facts_t; DIALOGUE-57): its own disposition from the actor
 * record (the scripts' SetDisposition and ModDisposition included) when the actor table has it, else BASE; same race,
 * the player's Personality, crime level, faction ranks, a disease (a common or a blight one in the player's spells,
 * OpenMW hasCommonDisease / hasBlightDisease) and a drawn weapon (the hands up without a torch: OpenMW's draw state
 * Weapon). Charm: the summed magnitude of the Charm effects on the NPC (DIALOGUE-DISPOSITION-CHARM-ZERO-67; OpenMW 0.53
 * mwmechanics/mechanicsmanagerimp.cpp getDerivedDisposition adds it last, read, not copied): a cast, a scroll's or an
 * item's Charm lands in the effect pool as any effect does (AW_MwscriptLand) and counts while it lasts; it never becomes
 * the NPC's own disposition (the goodbye leaves it out, aw_dialwin.c). It was read as 0. */
static int standing_rank(const char *faction,int *expelled){*expelled=AW_StandingExpelled(faction);return AW_StandingRank(faction);}
static int player_diseased=-1;   /* the last read (a disk read: never on the engage tick), -1 not read yet */
static int disposition_diseased(int read){
    if(read && AW_MwscriptActors() && AW_ActorPlayer()!=NULL)
        player_diseased=player_disease(2) || player_disease(3);   /* the conditions' kept answer (above) */
    return player_diseased>0;
}
static int disposition_weapon_drawn(void){
    edict_t *p;eval_t *goal,*torch;
    if(!sv.active || svs.maxclients<1 || !(p=svs.clients[0].edict))return 0;
    goal=GetEdictFieldValue(p,"aw_hand_goal");torch=GetEdictFieldValue(p,"aw_torch");
    /* the spell stance is not a drawn weapon (OpenMW DrawState::Spell; READY-MAGIC-SHOWS-WEAPON-65) */
    return goal && AW_HandShowsWeapon(goal->_float==1,aw_magic_readied) && !(torch && torch->_float!=0);
}
static float disposition_charm(unsigned long reference){
    float m;
    if(!reference || !AW_MwscriptActors())return 0;
    m=AW_EffectsMagnitude((uint32_t)reference,AW_EFFECT_CHARM,AW_EFFECT_NO_ARG);
    return m==m?m:0;
}
/* DISPOSITION-PRICES-BASE-PERSONALITY-75: the player's attribute I (6 Personality, 7 Luck) as OpenMW 0.53 reads it in
 * getDerivedDisposition 491-494, getBarterOffer 578-583, the haggle (mwgui/tradewindow.cpp 76-81) and the persuasion
 * ratings: getModified(), the base with its modifier and less its damage, not below 0 (aw_levelup_rules.c
 * AW_LevelupModified): a Fortify Personality or Luck on the player (a potion, a spell, a scroll), a birthsign's
 * attribute ability (The Lady's Personality) and a Damage or Drain. Before, the base alone was read: none of those
 * changed a disposition, a price or a persuasion roll. */
static float player_attribute(int i){
    float m[8];
    if(i<0 || i>=8)return 0;
    AW_LevelupModified(&aw_character,m);
    return m[i];
}
/* MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68: GetDisposition reads a person's derived disposition toward the player,
 * as OpenMW 0.53 mwscript/statsextensions.cpp OpGetDisposition 777-789 does (MechanicsManager::getDerivedDisposition,
 * mechanicsmanagerimp.cpp 475-560, held to 0 .. 100), and 0 for anything that is not a person (a creature): the
 * person's own disposition (the record, with the scripts' and the conversations' changes) and the crime's temporary
 * change, its race against the player's, the player's modified Personality, the faction reaction by the player's rank,
 * the bounty, a disease, a drawn weapon and a Charm on it, worked by the conversation's own rule (aw_dial.c
 * AW_DialDisposition through aw_dialwin.c AW_DialWindowDerived, which holds the game settings and faction reactions).
 * The same number as the conversation's bar and the barter window's (dbg barter status "disposition D"). Before, it
 * read the record's own disposition, without any of those terms and without the bound. */
static int disposition_derived(const aw_actor_t *a){
    aw_dial_facts_t f;aw_actor_base_t b;char race[64],faction[64];int own;
    if(!a || !AW_ActorBase(a->base,&b) || b.kind!=0)return 0;
    own=(int)AW_ActorStat(a,AWA_DISPOSITION);
    memset(&f,0,sizeof(f));
    f.base=own+AW_CrimeDispositionOf(a->reference);f.rank=standing_rank;f.bounty=AW_StandingCrime();
    f.personality=aw_character.valid?player_attribute(6):50.0f;
    f.diseased=disposition_diseased(1);f.weapon_drawn=disposition_weapon_drawn();f.charm=disposition_charm(a->reference);
    if(aw_character.valid && b.race!=AW_ACTOR_NONE && read_string(b.race,race,sizeof(race)))
        f.same_race=same_id(race,aw_races[aw_character.race].id);
    if(b.faction!=AW_ACTOR_NONE && read_string(b.faction,faction,sizeof(faction)) && faction[0])f.faction=faction;
    return AW_DialWindowDerived(&f,own);
}
static int crime_set_global(const char *name,int value);   /* below, CRIME-59 */
void AW_MwscriptDispositionFacts(const char *record,unsigned long reference,int base,const char *faction,aw_dial_facts_t *f){
    int row=-1;aw_actor_base_t b;aw_actor_t *a;char race[64];
    memset(f,0,sizeof(*f));
    f->base=base;f->faction=faction;f->rank=standing_rank;f->bounty=AW_StandingCrime();
    f->personality=aw_character.valid?player_attribute(6):50.0f;
    f->diseased=disposition_diseased(1);f->weapon_drawn=disposition_weapon_drawn();f->charm=disposition_charm(reference);
    /* CRIME-59: a conversation opens: the crime gold globals the guards' lines test (updateDialogueGlobals) */
    AW_CrimeDialogueGlobals(crime_set_global,AW_StateGet(&aw_state,AW_ITEM,"gold_001"));
    if(!AW_MwscriptActors() || !record || (row=AW_ActorFind(record))<0 || !AW_ActorBase(row,&b))return;
    if(reference && (a=AW_ActorGet((uint32_t)reference,row,0))!=NULL)f->base=(int)AW_ActorStat(disposition_restore(a),AWA_DISPOSITION);
    else f->base=disposition_kept(reference,f->base);
    f->base+=AW_CrimeDispositionOf(reference);   /* the crime's temporary change (OpenMW crime disposition modifier) */
    if(aw_character.valid && b.race!=AW_ACTOR_NONE && read_string(b.race,race,sizeof(race)))
        f->same_race=same_id(race,aw_races[aw_character.race].id);
}
/* Persuasion (DIALOGUE-COMPLETE-58): the player's and the speaker's persuasion stats, the speaker's Fight and Flee;
 * the speaker's actor record (made when it has none yet: a persuasion changes it). 1 when the speaker's record is there. */
static aw_actor_t *speaker_actor(const char *record,unsigned long reference){
    int row;
    if(!AW_MwscriptActors() || !record || (row=AW_ActorFind(record))<0)return NULL;
    return disposition_restore(AW_ActorGet((uint32_t)reference,row,1));
}
int AW_MwscriptPersons(const char *record,unsigned long reference,aw_dial_person_t *player,aw_dial_person_t *npc,
                       int *fight,int *flee){
    aw_actor_t *a=speaker_actor(record,reference);aw_actor_base_t b;
    memset(player,0,sizeof(*player));memset(npc,0,sizeof(*npc));player->fatigue=npc->fatigue=1;*fight=*flee=0;
    if(aw_character.valid){
        player->personality=player_attribute(6);player->luck=player_attribute(7);   /* modified (above) */
        player->speechcraft=aw_character.skills[25];player->mercantile=aw_character.skills[24];
        player->level=(float)aw_character.level;player->reputation=(float)AW_StandingReputation();
        player->fatigue=aw_character.maximum[2]>0?aw_character.current[2]/aw_character.maximum[2]:1;
    }
    if(!a || !AW_ActorBase(a->base,&b))return 0;
    npc->personality=AW_ActorStat(a,AWA_ATTRIBUTE+6);npc->luck=AW_ActorStat(a,AWA_ATTRIBUTE+7);
    npc->speechcraft=AW_ActorStat(a,AWA_SKILL+25);npc->mercantile=AW_ActorStat(a,AWA_SKILL+24);
    npc->level=AW_ActorStat(a,AWA_LEVEL);npc->fatigue=AW_ActorRatio(a,AWA_FATIGUE);
    /* its own reputation with the scripts' changes (MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68, person_reputation) */
    {int own=person_reputation(a);npc->reputation=(float)(own>=0?own:(int)b.reputation);}
    *fight=(int)AW_ActorStat(a,AWA_FIGHT);*flee=(int)AW_ActorStat(a,AWA_FLEE);
    npc->creature=b.kind==1;   /* TRANSACTIONS-AS-ORIGINAL-75: a creature's prices are the base (getBarterOffer) */
    return 1;
}
/* DIALOGUE-RING-DISPOSITION-CHECK-60: the speaker's own (base) disposition now, from its actor record with the
 * scripts' changes in it (a result's ModDisposition / SetDisposition), else the world change list's, else FALLBACK;
 * and that value set (OpenMW DialogueManager writes it at every persuasion: NpcStats::setBaseDisposition). */
int AW_MwscriptSpeakerDisposition(const char *record,unsigned long reference,int fallback){
    int row;aw_actor_t *a;
    if(!AW_MwscriptActors() || !record || (row=AW_ActorFind(record))<0)return fallback;
    if(reference && (a=AW_ActorGet((uint32_t)reference,row,0))!=NULL)return (int)AW_ActorStat(disposition_restore(a),AWA_DISPOSITION);
    return disposition_kept(reference,fallback);
}
void AW_MwscriptSetSpeakerDisposition(const char *record,unsigned long reference,int disposition){
    aw_actor_t *a=speaker_actor(record,reference);
    if(!a)return;
    AW_ActorSetStat(a,AWA_DISPOSITION,(float)disposition);disposition_keep(a);
    AW_MwvmStateChanged();
}
/* The speaker's own disposition, Fight and Flee set (the actor record, saved with the game). */
void AW_MwscriptSetSpeaker(const char *record,unsigned long reference,int disposition,int fight,int flee){
    aw_actor_t *a=speaker_actor(record,reference);
    if(!a)return;
    if(disposition>=0){AW_ActorSetStat(a,AWA_DISPOSITION,(float)disposition);disposition_keep(a);}
    if(fight>=0)AW_ActorSetStat(a,AWA_FIGHT,(float)fight);
    if(flee>=0)AW_ActorSetStat(a,AWA_FLEE,(float)flee);
    AW_MwvmStateChanged();
}
/* The player's gold (the scripts' item count of gold_001), changed by DELTA first. */
int AW_MwscriptPlayerGold(int delta){
    long gold=AW_StateGet(&aw_state,AW_ITEM,"gold_001");
    /* DBG-GIVE-MONEY-62: the sum held at the gold cap (aw_state.h AW_GOLD_MAX) before it could pass 32 bits */
    if(delta){gold=delta>0 && gold>AW_GOLD_MAX-delta?AW_GOLD_MAX:gold+delta;if(gold<0)gold=0;
              if(aw_tx_item)AW_TxFrom((unsigned long)__builtin_return_address(0));   /* dbg transactionlog */
              AW_StateSet(&aw_state,AW_ITEM,"gold_001",(int32_t)gold);AW_MwvmStateChanged();}
    return (int)AW_StateGet(&aw_state,AW_ITEM,"gold_001");
}
/* An NPC record's faction id (the actor table), "" when it has none or the table is not loaded. */
int AW_MwscriptActorFaction(const char *record,char *out,int capacity);
int AW_MwscriptActorFaction(const char *record,char *out,int capacity){
    int row;aw_actor_base_t b;
    out[0]=0;
    if(!AW_MwscriptActors() || !record || (row=AW_ActorFind(record))<0 || !AW_ActorBase(row,&b) ||
       b.faction==AW_ACTOR_NONE || !read_string(b.faction,out,capacity))return 0;
    return out[0]!=0;
}
static const aw_glut_live_t live={live_journal,live_dead,live_item,live_rank,live_global,live_function,live_local};

/* --- loading and the map's objects --- */
/* a new game (aw_save.c AW_SaveReset, every opening and quick start): its run-once scripts start on the next tick */
static int new_game_pending,new_game_started;static unsigned long new_games;
static int after_census_row=-1;   /* DBG-HORS-AFTER-CENSUS-67 (AW_MwscriptAfterCensus): New Game drops a pending one */
/* DBG-AW-ENDGAME-START-72 (AW_MwscriptEndgameStart): the script asked for, and the ticks left to wait for its items
 * before the gear goes on (0: nothing to put on), and the ticks waited for the player's body (endgame_start); New Game
 * drops them */
static int endgame_row=-1,endgame_wait,endgame_body;
static void new_game_hook(void){new_game_pending=1;new_game_started=0;after_census_row=-1;endgame_body=0;endgame_row=-1;endgame_wait=0;}
static int load(void){
    FILE *f=NULL;int length,i,n;unsigned char head[16];uint32_t wanted;char name[64];long base;
    if(resident || load_failed)return resident!=NULL;
    load_failed=1;string_cache_clear();results_close();
    length=COM_FOpenFile(FILE_NAME,&f);
    if(!f){load_why="no id1/mwscript.awm in this image";Con_Printf("MWScript: no %s in this image.\n",FILE_NAME);return 0;}
    file_bytes=length>0?(unsigned long)length:0;
    if(length<16 || fread(head,1,16,f)!=16 || memcmp(head,"AWMS",4)){
        fclose(f);load_why="the file is not AWMS";Con_Printf("MWScript: bad file.\n");return 0;}
    wanted=((uint32_t)head[12]<<24)|((uint32_t)head[13]<<16)|((uint32_t)head[14]<<8)|head[15];
    if(wanted<16 || wanted>MAX_RESIDENT || wanted>(uint32_t)length || !(resident=(unsigned char *)AW_TryMalloc(wanted))){
        fclose(f);load_why="no memory for its resident part";Con_Printf("MWScript: cannot keep %lu bytes.\n",(unsigned long)wanted);return 0;}
    memcpy(resident,head,16);
    if(fread(resident+16,1,wanted-16,f)!=wanted-16){fclose(f);free(resident);resident=NULL;load_why="read error";return 0;}
    fclose(f);resident_bytes=wanted;
    if(!AW_MwvmLoad(resident,resident_bytes,&host)){
        free(resident);resident=NULL;load_why="the interpreter refused it (format or version)";Con_Printf("MWScript: refused.\n");return 0;}
    AW_MwscriptResultsPrepare();   /* MWSCRIPT-RESULT-LONG-FRAME-62: the results' index at the load, not in a talk */
    n=AW_MwvmTopicCount();
    topic_offsets=(int *)AW_TryMalloc(sizeof(int)*(n+1));topic_values=(int32_t *)AW_TryMalloc(sizeof(int32_t)*(n+1));
    topic_names=(char *)AW_TryMalloc(64*(n+1));
    if(!topic_offsets || !topic_values || !topic_names){
        load_why="no memory for the journal names";Con_Printf("MWScript: no memory for the journal names.\n");return 0;}
    f=NULL;length=COM_FOpenFile(FILE_NAME,&f);
    base=f?ftell(f):0;     /* the file's start (inside a PAK it is not 0) */
    /* ARRIVAL-LONG-FRAME-DEV6-59: the topics' names from the string section read ONCE into memory (one seek, one
     * read); a name per seek refilled the 16 KB file buffer twice per topic, about 6.9 s of the first play frame */
    {uint32_t off,rows,bytes;unsigned char *strs=NULL;
     if(f && length>0 && AW_MwvmSection("STRS",&off,&rows,&bytes) && bytes>=4*rows && bytes<=(uint32_t)length &&
        (strs=(unsigned char *)AW_TryMalloc(bytes))!=NULL &&
        !fseek(f,base+(long)off,SEEK_SET) && fread(strs,1,bytes,f)==bytes){
         for(i=0;i<n;i++){
             int index=AW_MwvmTopicName(i),k=0;uint32_t at;
             name[0]=0;
             if(index>=0 && (uint32_t)index<rows){
                 const unsigned char *b=strs+4*index;
                 at=4*rows+(((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|b[3]);
                 while(at<bytes && k<(int)sizeof(name)-1 && strs[at])name[k++]=(char)strs[at++];
                 name[k]=0;
             }
             topic_offsets[i]=64*i;topic_values[i]=0;strcpy(topic_names+64*i,name);
         }
         {   /* the first and last names checked against the per-name read (the section's bounds are right) */
             char check[64];int t,bad=0;
             for(t=0;t<n;t+=(n>1?n-1:1)){
                 if(!read_string_from(f,base,AW_MwvmTopicName(t),check,sizeof(check)))check[0]=0;
                 if(strcmp(check,topic_names+64*t))bad=1;
                 if(n<=1)break;
             }
             if(bad)Con_Printf("MWScript: the journal names read at once differ from the file's; read one by one.\n");
             else n=0;      /* done: the loop below has nothing left */
         }
         free(strs);
     }else if(strs)free(strs);}
    for(i=0;i<n;i++){
        topic_offsets[i]=64*i;topic_values[i]=0;
        if(!f || length<=0 || !read_string_from(f,base,AW_MwvmTopicName(i),name,sizeof(name)))name[0]=0;
        strcpy(topic_names+64*i,name);
    }
    if(f)fclose(f);
    {uint32_t off,rows,b;      /* the known topics: one bit per TOPC row */
     if(AW_MwvmSection("TOPC",&off,&rows,&b) && rows>0 && rows<0x10000 &&
        (known_topics=(unsigned char *)AW_TryMalloc((rows+7)/8))!=NULL){
         topic_rows=(int)rows;topic_bytes=(int)((rows+7)/8);memset(known_topics,0,topic_bytes);}}
    load_failed=0;load_why="loaded";
    aw_glut_live=&live;     /* the dialogue conditions read the scripts' state from now on */
    script_import(&aw_ledger);   /* slice 4: the session's list (a save loaded before the scripts came) */
    Con_Printf("MWScript: %d scripts, %lu bytes kept.\n",AW_MwvmScriptCount(),resident_bytes);
    return 1;
}
/* The loaded room's stable interior number: worldspawn _aw_cell_int (tools/cell_numbers.py); 0 outdoors. */
static long map_cell_number(void){
    const char *p=sv.worldmodel?sv.worldmodel->entities:NULL,*key;long n=0;
    if(!p)return 0;
    key=strstr(p,"\"_aw_cell_int\"");
    if(!key || key>strchr(p,'}'))return 0;      /* worldspawn only: the first entity */
    key+=14;
    while(*key==' ' || *key=='\t')key++;
    if(*key!='"')return 0;
    for(key++;*key>='0' && *key<='9' && n<100000;key++)n=n*10+(*key-'0');
    return *key=='"'?n:0;
}
/* ROOM-SHIFT-ACTOR-ANCHOR-72: the loaded room's cell name (worldspawn _aw_cell_id, tools/cell_numbers.py) into OUT;
 * 1 found (whole), 0 none or longer than OUT */
static int map_cell_name(char *out,int capacity){
    const char *p=sv.worldmodel?sv.worldmodel->entities:NULL,*key,*end;int n=0;
    if(capacity>0)out[0]=0;
    if(!p || capacity<2)return 0;
    key=strstr(p,"\"_aw_cell_id\"");end=strchr(p,'}');
    if(!key || !end || key>end)return 0;        /* worldspawn only: the first entity */
    key+=13;
    while(*key==' ' || *key=='\t')key++;
    if(*key!='"')return 0;
    for(key++;*key && *key!='"' && *key!='\n' && n<capacity-1;key++)out[n++]=*key;
    out[n]=0;
    return *key=='"' && n>0;
}
static int console_cells(aw_mwcon_cells_t *t);
static unsigned long frames_table,frames_edict,frames_none;
/* ROOM-SHIFT-ACTOR-ANCHOR-72 (v0.0.72): the loaded room map's frame. A room map holds its cell's positions at a quarter
 * scale after the room's recentring (tools/mwscript/rooms.py room_table, tools/town_interiors.py recentre_cell: two
 * rooms of Vivec are recentred), so map units = game units / 4 + SHIFT with SHIFT = -recentring / 4, read from the
 * room's own row of the compiled file's cell table (CELN, tools/mwscript/awms.py cell_rows: the cell the worldspawn's
 * _aw_cell_id names, a room, of the map's number). Until then the shift was the first scripted edict's origin minus its
 * source / 4; that edict is often an actor the room bake stood on the floor or an effect moved off its record, so the
 * room's placed items, the focus box, GetPos, script placements and sound markers were off by that move (on the
 * v0.0.72-dev7 image by over 1 unit in 268 of 1,323 room maps: the Heart Ring 14.8 under the Facility Cavern's floor),
 * and Vivec, Redoran Temple Shrine (no such edict) off by its whole recentring. 1 found; 0 (SHIFT untouched): no table
 * (an older file), no name, no such room row. */
static int room_frame(long room,float shift[3]){
    aw_mwcon_cells_t t;aw_mwcon_cell_t row;char name[AW_MWCON_TEXT];int i;
    if(room<=0 || !map_cell_name(name,sizeof(name)) || !console_cells(&t) || AW_MwConsoleCellFind(&t,name,&row)!=1 ||
       row.kind!=AW_MWCON_CELL_ROOM || row.number!=room)return 0;
    for(i=0;i<3;i++)shift[i]=-row.offset[i]*0.25f;
    return 1;
}
#define ROOM_ROWS 256
static unsigned char room_rows[ROOM_ROWS][24];
static int compare_refs(const void *a,const void *b){
    uint32_t x=*(const uint32_t *)a,y=*(const uint32_t *)b;return x<y?-1:x>y;
}
/* A new map, with or without the scripts (PICKUP-E-OWNED-NO-TAKE-58: the taken items are object state too, so this
 * runs while the scripts are off or refused): the edicts by reference, and what was disabled or taken stays hidden. */
static void attach_objects(void){
    int i;edict_t *e;eval_t *v;
    edict_ref_count=0;
    for(i=1;i<sv.num_edicts && edict_ref_count<EDICT_REFS;i++){
        e=EDICT_NUM(i);if(e->free)continue;
        v=field_ref(e);if(!v || v->_float<=0)continue;
        edict_refs[edict_ref_count].ref=(uint32_t)v->_float;edict_refs[edict_ref_count++].entity=i;
    }
    qsort(edict_refs,edict_ref_count,sizeof(edict_refs[0]),compare_refs);
    leaving_count=0;             /* a map change took this map's actors with it (PositionCell, v0.0.62) */
    /* the object state: what a script disabled or the player took stays hidden on this map too */
    if(aw_ledger_on){ledger_attach();return;}      /* CELL-CHANGES-59: this map's rows of the world change list */
    for(i=0;i<object_count;i++)if(objects[i].disabled){objects[i].entity=-1;object_hide(&objects[i]);}
}
/* MWSCRIPT-UNPLACED-ATTACH-62 (OpenMW 0.51 mwclass/creaturelevlist.cpp: a levelled list's pick is an actor of that
 * record, its script runs as a placed actor's): aw_actors.c hands over each actor a levelled list gave as it spawns
 * (its entity and its record's hash, the actor table's base hash); queued, then attached under the list's reference
 * after the map's own bindings (attach_map would otherwise park it at once). Cost: one binary search of the LACT
 * rows per levelled spawn. */
#define LEVELLED_QUEUE 32
static struct {int entity;uint32_t ref,hash;} levelled_queue[LEVELLED_QUEUE];static int nlevelled;
static unsigned long levelled_attached,levelled_refused;
static void levelled_spawned(edict_t *e,unsigned hash){
    eval_t *v;
    if(!e || e->free || nlevelled>=LEVELLED_QUEUE || !(v=field_ref(e)) || v->_float<=0)return;
    levelled_queue[nlevelled].entity=NUM_FOR_EDICT(e);levelled_queue[nlevelled].ref=(uint32_t)v->_float;
    levelled_queue[nlevelled++].hash=hash;
}
static void levelled_flush(void){
    int i,script,k;
    for(i=0;i<nlevelled;i++){
        edict_t *e=edict_of(levelled_queue[i].entity);eval_t *v;aw_mwvm_instance_t *in;
        if(!e || e->free || !(v=field_ref(e)) || (uint32_t)v->_float!=levelled_queue[i].ref ||
           !AW_MwvmLevelledScript(levelled_queue[i].hash,&script))continue;
        /* the list rolled another actor since (a respawn): the old pick's values are parked, the new one attached */
        for(k=0;k<AW_MwvmInstanceCount();k++)
            if((in=AW_MwvmInstance(k))!=NULL && (in->flags&(AWI_USED|AWI_GLOBAL))==AWI_USED &&
               in->reference==levelled_queue[i].ref && (int)in->script!=script){AW_MwvmDetach(levelled_queue[i].ref);break;}
        if(attach_script(levelled_queue[i].ref,script,map_room?AWB_INTERIOR:0,levelled_queue[i].entity,e->v.origin)>=0)
            levelled_attached++;
        else levelled_refused++;
    }
    nlevelled=0;
}
/* MWSCRIPT-INVENTORY-HITONME-62 (OpenMW 0.51 mwworld/localscripts.cpp addCell, AddContainerItemScriptsVisitor: the
 * scripts of the items in the active cells' containers, NPCs and creatures run, each on its item): the BIND_HELD rows
 * of this map (tools/mwscript/compiler.py held_bindings) attach under their held key while the holder still has an
 * item of that script: a container by its contents now (the loaded area's record and the world change list), an
 * actor by its live record when it has one (the area load makes them), else by its record's list. At most HELD_MAX a
 * map; a held item's values are not parked or saved (each visit starts them again). When the player gains an item of
 * such a script (taken from the container or the body), the held instances of that script are checked again. */
#define HELD_MAX 32
static int held_attached_now;
static unsigned long held_attached,held_absent,held_over;
static int held_present(uint32_t holder,int entity,int script){
    aw_container_item_t items[AW_CONTAINER_ITEMS];int n=AW_ContainerContents(holder,items,AW_CONTAINER_ITEMS,NULL),i,s,slot;
    if(n>=0){
        for(i=0;i<n;i++)
            if(items[i].count>0 && AW_MwvmPcAddRow(AW_MwvmTextHash(items[i].id,(int)strlen(items[i].id)),&s,&slot) &&
               s==script)return 1;
        return 0;
    }
    {edict_t *e=entity>0?edict_of(entity):NULL;aw_actor_t *a;int row,ids[32],counts[32],worn[32];char id[40];
     if(!e || e->free || !AW_MwscriptActors() || (row=row_of_edict(e))==AW_ACTOR_NONE ||
        !(a=AW_ActorGet(holder,row,0)))return 1;     /* no live record: the record's own list holds it */
     n=AW_ActorItems(a,ids,counts,worn,32);
     for(i=0;i<n;i++)
         if(counts[i]>0 && AW_ActorItemId(ids[i],id,sizeof(id)) &&
            AW_MwvmPcAddRow(AW_MwvmTextHash(id,(int)strlen(id)),&s,&slot) && s==script)return 1;
     return 0;}
}
static int held_attach(uint32_t ref,int script,int flags,int entity,const float origin[3]){
    int k;
    if(held_attached_now>=HELD_MAX){held_over++;return -1;}
    if(!held_present(AWB_HELD_HOLDER(ref),entity,script)){held_absent++;return -1;}
    if((k=attach_script(ref,script,flags,-1,origin))>=0){held_attached++;held_attached_now++;}
    return k;
}
/* the player gained an item of SCRIPT: a held instance of it whose holder no longer has one stops */
static void held_recheck(int script){
    int k;
    for(k=0;k<AW_MwvmInstanceCount();k++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(k);uint32_t holder;
        if(!in || (in->flags&(AWI_USED|AWI_GLOBAL))!=AWI_USED || !AWB_HELD_KEY(in->reference) || (int)in->script!=script)
            continue;
        holder=AWB_HELD_HOLDER(in->reference);
        if(!held_present(holder,entity_of_reference(holder),script)){AW_MwvmDetach(in->reference);held_absent++;
                                                                     if(held_attached_now>0)held_attached_now--;}
    }
}
/* SOUND-MARKERS-58 (OpenMW 0.53 mwclass/light.cpp Light::insertObject: a placed light that is not off by default plays
 * its record's sound looped at its place, playSound3D with volume 1): the loaded map's rows of the LSND section
 * (tools/mwscript/awms.py; 24 bytes as a BIND row, the script's place holding the sound's SNDS row), sorted with every
 * outdoor row (an exterior cell's, a presented district's) first, then the rooms' by their number. Outdoors the
 * outdoor rows inside the map are placed as BIND's are; in a room its own rows, found by a binary search, at a quarter
 * of their source position plus the room's shift. Each one an area source keyed by its row, silent while its light is
 * taken or disabled (aw_arealoop_gone). An older file has no LSND: no light sounds. */
static unsigned long light_sounds_placed,light_sounds_refused;
static uint32_t lsnd_u32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static int lsnd_room_row(const unsigned char *row){return (((row[6]<<8)|row[7])&(AWB_INTERIOR|AWB_PRESENTED))==AWB_INTERIOR;}
static void attach_light_sounds(FILE *f,long base,int outdoors,long room,const vec3_t shift){
    uint32_t offset,rows,bytes,lo=0,hi,r;unsigned char row[24];int i;
    if(!AW_MwvmSection("LSND",&offset,&rows,&bytes) || !rows || bytes<24u*rows)return;
    hi=rows;
    if(!outdoors){
        if(!room)return;
        while(lo<hi){   /* the first row of this room: every outdoor row sorts before the rooms */
            uint32_t mid=lo+(hi-lo)/2;
            if(fseek(f,base+(long)offset+24L*(long)mid,SEEK_SET) || fread(row,1,24,f)!=24)return;
            if(!lsnd_room_row(row) || ((row[8]<<8)|row[9])<room)lo=mid+1;else hi=mid;
        }
    }
    if(fseek(f,base+(long)offset+24L*(long)lo,SEEK_SET))return;
    for(r=lo;r<rows;r++){
        unsigned char hash[8];int sound,centis,vol,near_units,far_units;float source[3];vec3_t local;sfx_t *s;
        if(fread(row,1,24,f)!=24)break;
        if(lsnd_room_row(row)!=!outdoors)break;
        if(!outdoors && ((row[8]<<8)|row[9])!=room)break;
        for(i=0;i<3;i++)source[i]=(float)(int32_t)lsnd_u32(row+12+4*i);
        if(outdoors){
            if(!AW_SourceToWorld(sv.name,source,local) || !AW_WorldContains(sv.name,local))continue;
        }else for(i=0;i<3;i++)local[i]=source[i]*0.25f+shift[i];
        sound=(row[4]<<8)|row[5];
        if(!AW_MwvmSound(sound,hash,&centis,&vol,&near_units,&far_units) || !(s=pool_sound(hash)))continue;
        if(AW_AreaLoopStart(AW_AREALOOP_LIGHT(r),s,local,AW_AreaLoopRecordVolume(vol),near_units*0.25f,far_units*0.25f,
                            lsnd_u32(row)))light_sounds_placed++;
        else light_sounds_refused++;
    }
}
/* ACTIVATOR-OWN-SOUND-SILENT-70 (OpenMW 0.53 mwmechanics/character.cpp: an animated activator, container, door or light
 * loops its idle group and plays each 'sound: ID' key as it passes, playSound3D at the object with volume 1): the
 * loaded map's rows of the OSND section (tools/mwscript/objectsound.py; 28 bytes, an LSND row and u16 the idle group's
 * length, u16 the key's time after its start, hundredths of a second), found and placed as the lights' rows are. Each
 * a timed one-shot of the area sounds keyed by its row (aw_arealoop.h AW_AreaLoopPulse), first at its key's time from
 * the map change, silent while its object is taken or disabled. An older file has no OSND: no object sounds. */
static unsigned long object_sounds_placed,object_sounds_refused;
static void attach_object_sounds(FILE *f,long base,int outdoors,long room,const vec3_t shift){
    uint32_t offset,rows,bytes,lo=0,hi,r;unsigned char row[28];int i;
    if(!AW_MwvmSection("OSND",&offset,&rows,&bytes) || !rows || bytes<28u*rows)return;
    hi=rows;
    if(!outdoors){
        if(!room)return;
        while(lo<hi){   /* the first row of this room: every outdoor row sorts before the rooms */
            uint32_t mid=lo+(hi-lo)/2;
            if(fseek(f,base+(long)offset+28L*(long)mid,SEEK_SET) || fread(row,1,28,f)!=28)return;
            if(!lsnd_room_row(row) || ((row[8]<<8)|row[9])<room)lo=mid+1;else hi=mid;
        }
    }
    if(fseek(f,base+(long)offset+28L*(long)lo,SEEK_SET))return;
    for(r=lo;r<rows;r++){
        unsigned char hash[8];int sound,centis,vol,near_units,far_units;float source[3];vec3_t local;sfx_t *s;
        if(fread(row,1,28,f)!=28)break;
        if(lsnd_room_row(row)!=!outdoors)break;
        if(!outdoors && ((row[8]<<8)|row[9])!=room)break;
        for(i=0;i<3;i++)source[i]=(float)(int32_t)lsnd_u32(row+12+4*i);
        if(outdoors){
            if(!AW_SourceToWorld(sv.name,source,local) || !AW_WorldContains(sv.name,local))continue;
        }else for(i=0;i<3;i++)local[i]=source[i]*0.25f+shift[i];
        sound=(row[4]<<8)|row[5];
        if(!AW_MwvmSound(sound,hash,&centis,&vol,&near_units,&far_units) || !(s=pool_sound(hash)))continue;
        if(AW_AreaLoopPulse(AW_AREALOOP_OBJECT(r),s,local,AW_AreaLoopRecordVolume(vol),near_units*0.25f,
                            far_units*0.25f,lsnd_u32(row),((row[24]<<8)|row[25])/100.0f,
                            ((row[26]<<8)|row[27])/100.0f))object_sounds_placed++;
        else object_sounds_refused++;
    }
}
static void attach_map(void){
    FILE *f=NULL;int length,i,k,nroom=0,anchored=0,framed;long base,room;uint32_t offset,rows,bytes,r;unsigned char row[24];
    vec3_t local,shift;float source[3];edict_t *e;int outdoors;
    attaching=1;   /* a table the build planned running out here is a clear stop (host_full); the caller clears it */
    AW_MwvmBeginMap();held_attached_now=0;
    /* Room or outdoors: outdoors when the shared conversion (aw_world.c) knows this map, a region map or, since
     * CHIM-FRAME-SOURCE-CONVERSION-59, the loaded CHIM frame map (a streamed town counts as outdoors, its placements
     * and GetPCCell by the original's exterior cells); a room map (compiled or a CHIM room) has neither. */
    {float zero[3]={0,0,0};vec3_t at;    /* the player's cell: a room's number (its shift comes with the bindings) */
     map_room=AW_SourceToWorld(sv.name,zero,at)?0:map_cell_number();room_shift[0]=room_shift[1]=room_shift[2]=0;}
    water_room_attach();     /* the room's own water level (GETWATERLEVEL-COLUMN-NOT-ROOM-67) */
    for(i=0;i<LOOPS;i++)if(loops[i].used)loop_stop(i);
    AW_AreaLoopReset();      /* SOUND-MARKERS-58: the last map's area sources go; its samples are freed once this
                              * map's first script tick has started its own (area_settle_pending) */
    area_settle_pending=1;
    memset(says,0,sizeof(says));
    if(!AW_MwvmSection("BIND",&offset,&rows,&bytes))return;
    length=COM_FOpenFile(FILE_NAME,&f);if(!f)return;
    base=ftell(f);
    if(length<=0 || fseek(f,base+(long)offset,SEEK_SET)){fclose(f);return;}
    source[0]=source[1]=source[2]=0;
    outdoors=AW_SourceToWorld(sv.name,source,local);
    room=outdoors?0:map_cell_number();
    shift[0]=shift[1]=shift[2]=0;
    /* ROOM-SHIFT-ACTOR-ANCHOR-72: a room's frame from its row of the cell table; an edict anchor only without one */
    if((framed=room_frame(room,shift))!=0)frames_table++;
    for(r=0;r<rows;r++){
        uint32_t ref;int script,flags,entity;
        if(fread(row,1,24,f)!=24)break;
        bindings_read++;
        ref=((uint32_t)row[0]<<24)|((uint32_t)row[1]<<16)|((uint32_t)row[2]<<8)|row[3];
        script=(row[4]<<8)|row[5];flags=(row[6]<<8)|row[7];
        for(i=0;i<3;i++){
            const unsigned char *p=row+12+4*i;
            source[i]=(float)(int32_t)(((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3]);
        }
        if(flags&AWB_HELD){
            /* an item a container or an actor holds: at its holder (an actor not spawned here waits for it) */
            entity=entity_of_reference(AWB_HELD_HOLDER(ref));
            if(entity>0){
                e=EDICT_NUM(entity);
                if(held_attach(ref,script,flags|AWB_INTERIOR*(!outdoors),entity,e->v.origin)<0)attach_refused++;
                continue;
            }
            if(flags&AWB_ACTOR)continue;
        }else entity=entity_of_reference(ref);
        if(entity>0){
            e=EDICT_NUM(entity);
            k=attach_script(ref,script,flags|AWB_INTERIOR*(!outdoors),entity,e->v.origin);
            if(k>=0)attach_edicts++;else attach_refused++;
            /* a room placed with a shift (recentred rooms): an edict of this room tells it, when the cell table does
             * not (a file without CELN); the edict must stand at its source / 4 for that (ROOM-SHIFT-ACTOR-ANCHOR-72) */
            if(room && !framed && (flags&AWB_INTERIOR) && ((row[8]<<8)|row[9])==room && !anchored){
                for(i=0;i<3;i++)shift[i]=e->v.origin[i]-source[i]*0.25f;
                anchored=1;
            }
            continue;
        }
        if(room && (flags&AWB_INTERIOR) && ((row[8]<<8)|row[9])==room){
            /* a placement in the loaded room with no edict (a sound marker, an activator): placed at its spot
             * once every row of the room has been read (an edict anchor may come later) */
            if(nroom<ROOM_ROWS)memcpy(room_rows[nroom++],row,24);else attach_refused++;
            continue;
        }
        /* a room row outdoors waits for its room; a presented district's row (AWB_PRESENTED: its moved place) is placed
         * on the district's frame, keeping AWB_INTERIOR (EXPANSION-SCRIPTS-NOT-ATTACHED-66) */
        if(!outdoors || ((flags&AWB_INTERIOR) && !(flags&AWB_PRESENTED)))continue;
        if(!AW_SourceToWorld(sv.name,source,local) || !AW_WorldContains(sv.name,local))continue;
        k=flags&AWB_HELD?held_attach(ref,script,flags,-1,local):attach_script(ref,script,flags,-1,local);
        if(k>=0)attach_places++;else attach_refused++;
    }
    /* SOUND-MARKERS-58: the map's lights with a sound of their own, from the same open file, placed as the bindings
     * are (a room's shift is known now: its anchors were in the bindings) */
    attach_light_sounds(f,base,outdoors,room,shift);
    attach_object_sounds(f,base,outdoors,room,shift);   /* and the animated objects' sound keys (OSND) */
    fclose(f);
    VectorCopy(shift,room_shift);
    if(room && !framed){if(anchored)frames_edict++;else frames_none++;}
    /* room maps are the source positions at a quarter scale (tools/prepare_quake.py SCALE), plus a room's shift */
    for(r=0;r<(uint32_t)nroom;r++){
        const unsigned char *p=room_rows[r];uint32_t ref=((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];
        for(i=0;i<3;i++){
            const unsigned char *q=p+12+4*i;
            local[i]=(float)(int32_t)(((uint32_t)q[0]<<24)|((uint32_t)q[1]<<16)|((uint32_t)q[2]<<8)|q[3])*0.25f+shift[i];
        }
        k=((p[6]<<8)|p[7])&AWB_HELD?held_attach(ref,(p[4]<<8)|p[5],(p[6]<<8)|p[7],-1,local):
                                     attach_script(ref,(p[4]<<8)|p[5],(p[6]<<8)|p[7],-1,local);
        if(k>=0)attach_rooms++;else attach_refused++;
    }
}
/* TOMB-MUSIC-OVER-AMBIENT-60: a dungeon ambience loop (a tomb's Haunted or spirit voices, a cave's drip or wind) is
 * playing on this map: the exploration music rests (aw_music.c AW_MusicAmbience; battle music still plays). */
static int ambience_playing(void){
    int i;for(i=0;i<LOOPS;i++)if(loops[i].used && loops[i].looping && loops[i].ambience)return 1;
    return 0;
}
/* --- who joins a fight (v0.0.63, COMBAT-ACTOR-VS-ACTOR-62; rules from OpenMW 0.51 mwmechanics/actors.cpp
 * engageCombat, written independently). Once a second, every live NPC or creature within the actors' processing range
 * (7168 original units) of the player that does not fight yet is checked against each fighter:
 *   allies: the actor it follows or escorts and the actors following or escorting it (AiPackage sideWithTarget,
 *     one level each way); an ally fighting X makes it aggressive to X, the player included; a guard's pursuit to
 *     arrest is no side (aw_ambient.c AW_AmbientLeaderOf: NULL for it; OpenMW aipackage.hpp 41, AiPursue keeps
 *     mSideWithTarget false; GUARDS-FIGHT-EACH-OTHER-65: read as a follow of the player, a pursuing guard joined
 *     against every actor fighting him, the other guard of the same crime too);
 *   guards (class Guard): a creature in a fight within fAlarmRadius makes a guard aggressive to it, unless the
 *     creature follows or escorts someone;
 * an aggressive actor joins only when it sees X and notices it (World::getLOS, MechanicsManager::awarenessCheck: the
 * crime rules' sight and detection here). The Fight-value aggression against the player stays the ambient tables'
 * (aw_ambient.c aggro). Not yet: OpenMW's "both sides are in combat with actor1" rule for player followers. */
static float join_clock;static unsigned long joins_allies,joins_guards;
static int crime_guard(edict_t *e);
static int fight_sheet(edict_t *e,aw_fighter_t *out){
    eval_t *v=field_source(e);aw_actor_t *a=record_of_edict(e);
    if(!a || (a->flags&AWL_DEAD) || !v || !v->string || !AW_CombatActorLoad(pr_strings+v->string,out))return 0;
    to_fighter(a,out);return 1;
}
/* SHOT-STRAY-ACTOR-NO-DAMAGE-70 (aw_combat.c shot_hit_bystander; not in aw_combat.h, the CHIM world's key): an actor in
 * no fight that a stray shot meets is struck on its live record's sheet (fight_sheet) and loses the health on that
 * record, its death by the scripts' death path (actor_world_hurt) */
extern int (*aw_combat_bystander_sheet)(struct edict_s *e,aw_fighter_t *out);
extern int (*aw_combat_bystander_hurt)(struct edict_s *e,float loss);
/* ACTOR-HEALTH-STATES-74 (aw_combat.c): a fight starts from the record and ends on it (aw_actorhealth.c) */
extern int (*aw_combat_sheet_load)(struct edict_s *e,aw_fighter_t *sheet);
extern int (*aw_combat_sheet_store)(struct edict_s *e,const aw_fighter_t *sheet);
extern void (*aw_combat_sheet_why)(const char *why);
/* MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76 (aw_combat.c AW_CombatLayCorpse): a saved death laid down again is the save's
 * death on its record, never a new one (saved_death below) */
extern int (*aw_combat_saved_death)(struct edict_s *e);
/* PLAYER-SHOT-ROUND-NOT-KEPT-70: the player's round a struck actor keeps (keep_round, below with the id lookups) */
extern int (*aw_combat_keep_round)(struct edict_s *e,const char *id);
static int keep_round(edict_t *e,const char *id);
/* COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69 (aw_combat.c aw_combat_noticed; not in aw_combat.h, the CHIM world's key): does
 * VICTIM, a person or a creature not yet in a fight, notice the player as his blow or shot reaches it. The original asks
 * the awareness check with the player as the one noticed and the victim as the observer (OpenMW 0.53
 * apps/openmw/mwclass/npc.cpp hit 643-656, mwmechanics/combat.cpp projectileHit 278-280 and getHitChance 329-331,
 * mechanicsmanagerimp.cpp awarenessCheck 1603-1674; read, not copied): the player's sneaking and his Chameleon and
 * Invisibility against the victim's Sneak, Agility, Luck, Blind and fatigue, more when the player is behind it. A
 * creature's Sneak is its Stealth value (its skills by specialization). From the live record in memory, the observer's
 * kept roll (aw_crime.c AW_CrimeNotices); a victim with no record notices him. */
extern int (*aw_combat_noticed)(struct edict_s *victim);
static int combat_noticed(edict_t *victim){
    aw_crime_thief_t t;aw_crime_observer_t o;aw_actor_t *a=victim && victim!=sv_player?record_of_edict(victim):NULL;
    if(!a || !sv_player)return 1;
    memset(&t,0,sizeof(t));t.fatigue_term=1;crime_thief(&t);
    memset(&o,0,sizeof(o));
    o.sneak=AW_ActorStat(a,AWA_SKILL+19);o.agility=AW_ActorStat(a,AWA_ATTRIBUTE+3);o.luck=AW_ActorStat(a,AWA_ATTRIBUTE+7);
    o.blind=a->reference?AW_EffectsMagnitude(a->reference,47,AW_EFFECT_NO_ARG):0;   /* Blind */
    o.fatigue_term=fatigue_term_of(a->dyn_cur[2],a->dyn_base[2]);
    return AW_CrimeNotices(victim,&o,sv_player,&t);
}
/* CREATURE-SHIELD-NEVER-BLOCKS-69 (aw_combat.c creature_shield, as above): the armour class of item ID as the item
 * catalogue holds it (0 light, 1 medium, 2 heavy; -1 not an armour piece it knows), read at a creature's fight start
 * (memory first: the records cache and the area tables, aw_inventory.c AW_InventoryRead) */
extern int (*aw_combat_armour_class)(const char *id);
static int armour_class_of(const char *id){
    aw_inventory_item_t it;
    if(!AW_InventoryRead(id,&it) || it.category!=AW_INV_ARMOUR || it.shield_class<0 || it.shield_class>2)return -1;
    return it.shield_class;
}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74, aw_combat.c worn_bound): the rating of the armour piece of AITM row ITEM for
 * a fighter with SKILLS (OpenMW 0.53 mwclass/armor.cpp getSkillAdjustedArmorRating: its armour x the skill of its class /
 * iBaseArmorSkill, its own armour when it weighs nothing; the class and the base skill from the item catalogue, as the
 * player's own pieces, aw_inventory.c); *CLASS its class (0 light, 1 medium, 2 heavy); -1 when the catalogue has no
 * such armour (the hook is aw_combat.c's, not in aw_combat.h: the CHIM world's key) */
extern float (*aw_combat_armour_value)(int item,const unsigned char *skills,int *klass);
static float armour_value_of(int item,const unsigned char *skills,int *klass){
    static const int class_skill[3]={AW_SK_LIGHT,AW_SK_MEDIUM,AW_SK_HEAVY};
    aw_inventory_item_t it;char id[64];
    if(!AW_ActorItemId(item,id,(int)sizeof(id)) || !AW_InventoryRead(id,&it) || it.category!=AW_INV_ARMOUR ||
       it.shield_class<0 || it.shield_class>2 || it.armor_skill_base<=0)return -1;
    if(klass)*klass=it.shield_class;
    return it.weight>0?(float)it.armor*skills[class_skill[it.shield_class]]/(float)it.armor_skill_base:(float)it.armor;
}
/* ACTOR-WEAPON-ALWAYS-ORDINARY-69 (aw_combat.c item_normal): the silver and magical flags of the weapon of AITM row ITEM
 * as the item catalogue holds them (the actor table's rows carry none; memory first, aw_inventory.c AW_InventoryRead);
 * -1 when the catalogue has no such weapon (the hook is aw_combat.c's, not in aw_combat.h: the CHIM world's key) */
extern int (*aw_combat_weapon_flags)(int item);
static int weapon_flags_of(int item){
    aw_inventory_item_t it;char id[64];
    if(!AW_ActorItemId(item,id,(int)sizeof(id)) || !AW_InventoryRead(id,&it) || it.category!=AW_INV_WEAPON)return -1;
    return it.weapon_flags&(AW_WEAPON_MAGICAL|AW_WEAPON_SILVER);
}
/* ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69 (aw_combat.c shield_broke): the shield that broke on actor E's arm in a fight leaves
 * every set that shows it, as a shield taken from it (aw_items.c AW_ItemsRecordChanged with none left); its record keeps
 * the item (the hook is aw_combat.c's, not in aw_combat.h) */
extern void (*aw_combat_item_broke)(struct edict_s *actor,int item);
static void item_broke(struct edict_s *e,int item){AW_ItemsRecordChanged(e,item,0);}
static void join_against(edict_t *e,edict_t *x){
    aw_fighter_t sheet;aw_actor_t *a=record_of_edict(e);
    if(!fight_sheet(e,&sheet))return;
    /* the one it joins against is its order's target (the resume after a load fights the same one) */
    AW_CombatEngageCause("it joins a fight (an ally's, or a guard's against a fighting creature)");
    if(x==sv_player){if(AW_CombatEngage(e,&sheet,NULL))order_set(a,AW_ACTOR_PLAYER_REF);}
    else if(AW_CombatEngageAgainst(e,&sheet,x,NULL))order_set(a,ref_of_edict(x));
    AW_CombatEngageCause(NULL);
}
static void join_fights(float dt){
    /* the fighters once (at most the combat layer's 16 slots), then each actor against them: the cost is the actors
     * in range x the fighters, once a second, and nothing while nobody fights */
    struct {edict_t *f,*t;const aw_fighter_t *ff;edict_t *leader;} fights[32];
    int i,j,nf=0;float range=7168*AW_MOVE_UNIT_SCALE,alarm;
    join_clock+=dt;if(join_clock<1)return;join_clock=0;
    if(!sv_player || sv_player->v.health<=0 || !AW_MwscriptActors())return;
    follower_hits_look();   /* GUARDS-FIGHT-EACH-OTHER-65: the followers' friendly hit counts, once a second */
    for(j=1;j<sv.num_edicts && nf<32;j++){
        edict_t *f=EDICT_NUM(j),*t;const aw_fighter_t *ff;int pl=0;
        if(f->free || f==sv_player || !(ff=AW_CombatFighter(f)) || ff->dead)continue;
        t=AW_CombatTargetOf(f,&pl);if(pl)t=sv_player;
        if(!t)continue;
        fights[nf].f=f;fights[nf].t=t;fights[nf].ff=ff;fights[nf].leader=AW_AmbientLeaderOf(f);nf++;
    }
    if(!nf)return;
    alarm=AW_CrimeAlarmRadius();
    for(i=1;i<sv.num_edicts;i++){
        edict_t *e=EDICT_NUM(i),*leader,*x=NULL;vec3_t d;int guard,why;
        if(e->free || e==sv_player || !is_actor(e) || AW_CombatFighter(e) || AW_ActorIsDead(e))continue;
        VectorSubtract(e->v.origin,sv_player->v.origin,d);
        if(DotProduct(d,d)>range*range)continue;
        /* SUMMONED-CREATURES-62 (v0.0.74): a summoned creature takes its summoner's foes by its own rule (summons_fight:
         * the summoner's hit attempt actor at once, never anyone who merely fights the player on sight) */
        {uint32_t r=ref_of_edict(e);if(r>=AW_ACTORS_SUMMONED && r<AW_ACTORS_SUMMONED+AW_ACTORS_SUMMONED_SLOTS)continue;}
        /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 (actors.cpp engageCombat 646-648, 757-759): one under its own kind's Calm
         * joins no ally's fight, nor a guard a creature's */
        {int mod[2];if(ai_effects_edict(e,mod)&AW_AI_FX_CALM){calm_joins++;continue;}}
        leader=AW_AmbientLeaderOf(e);guard=-1;why=0;
        for(j=0;j<nf && !x;j++){
            edict_t *f=fights[j].f,*t=fights[j].t;const aw_fighter_t *ff=fights[j].ff;
            if(f==e || t==e)continue;
            /* the player's own follower or escort: the player is its ally, so an actor fighting the player (it attacked
             * the player, or the player attacked it) becomes its enemy (OpenMW: the ally's hit attempt actor); a guard
             * pursuing the player is none (LEADER NULL: AiPursue sides with no one, aipackage.hpp 41) */
            if(leader==sv_player && t==sv_player){x=f;why=1;break;}
            /* an ally fights T: aggressive to T */
            if(f==leader || fights[j].leader==e){x=t;why=1;break;}
            /* a guard: a creature in a fight within fAlarmRadius, unless it follows or escorts someone; and a character
             * in werewolf form in a fight, a follower or not (actors.cpp 765-790: targetIsAggressiveCreature is isWerewolf
             * for a person, the followers' exception is the creatures'; WEREWOLF-FORM-NO-REACTION-71) */
            if(((ff->creature && !fights[j].leader) || (!ff->creature && AW_MwscriptWerewolfNpc(f))) && alarm>0){
                vec3_t g;
                if(guard<0)guard=crime_guard(e);
                VectorSubtract(f->v.origin,e->v.origin,g);
                if(guard && DotProduct(g,g)<=alarm*alarm){x=f;why=2;break;}
            }
        }
        if(!x || (x!=sv_player && x->free))continue;
        if(!AW_CrimeSight(e,x) || !detected(e,x))continue;   /* getLOS and the awareness check */
        join_against(e,x);
        if(why==1)joins_allies++;else joins_guards++;
    }
}
/* OPENING-REGRESSION-64: CharGenState is ONE value. The engine's opening keeps it in aw_state (AW_StoryReset sets
 * the game's 10 at New Game, the release and the presets -1: aw_story.c, aw_character.c); the scripts and the
 * dialogue filters read the interpreter's own global of that name (live_global), which starts at the file's start
 * value. Every tick, before any script runs: a change on the engine's side since the last sync goes into the
 * interpreter, else a script's own change (a SET of CharGenState) goes back into aw_state. One global lookup per file
 * load (the index is kept), then two reads per tick. */
static int chargen_global=-2;static int32_t chargen_synced=0x7fffffff;
/* DBG-HORS-AFTER-CENSUS-67: the bare 'dbg aw hors' asks for AW_AfterCensus, the script the builder writes from the
 * game's own chargen scripts and Sellus Gravius's results (tools/mwscript/aftercensus.py: the state of a player who has
 * walked out of the census office). It starts on the first tick after the new game's own start (the run-once scripts,
 * CharGen's switches), so its Enable calls are the last word; it runs once (it ends with StopScript). 0: the file is
 * not loaded or has no such script (an older disk). */
int AW_MwscriptAfterCensus(void){
    int s;char name[64];
    if(!load())return 0;
    for(s=0;s<AW_MwvmScriptCount();s++){
        read_string(AW_MwvmScriptName(s),name,sizeof(name));
        if(same_id(name,"AW_AfterCensus")){after_census_row=s;return 1;}
    }
    return 0;
}
static void after_census_start(void){
    if(after_census_row<0 || new_game_pending)return;
    AW_MwvmGlobalScriptSet(after_census_row,1);AW_MwvmStateChanged();
    Con_Printf("dbg aw hors: AW_AfterCensus started (row %d): the state after the census office, from the game's "
               "scripts.\n",after_census_row);
    after_census_row=-1;
}
/* DBG-AW-ENDGAME-START-72: 'dbg aw nerevarine' (aw_scene.c) asks for AW_EndgameStart, the script the builder writes
 * from the game's own records (tools/mwscript/endgamestart.py, config/endgame-start.json): the main quest's stages, the
 * tokens and the standing of the dialogue results and of the Moon-and-Star's own script, Vivec's gift, Sunder, Keening,
 * the armour and the potions of a player at the door of Dagoth Ur's first chamber. It starts with AW_AfterCensus, on
 * the first tick after the new game's own start, and runs once (it ends with StopScript). Its items arrive while it
 * runs; on a later tick the gear goes on as the inventory window's E puts an item on (the item's script asked first,
 * PCSkipEquip; its OnPCEquip set after): wraithguardScript then keeps wraithguardEquipped at 1 while Wraithguard is
 * worn, which ouch_sunder, ouch_keening and Dagoth Ur's greetings read. ENDGAME_WEAR is config/endgame-start.json's
 * "wear" (tests/test_endgame_start.py holds the two the same). 0: no such script on this disk. */
static const char *const endgame_wear[]={"wraithguard","sunder","moon_and_star","orcish_helm","orcish_cuirass",
    "orcish_pauldron_left","orcish_pauldron_right","orcish_greaves","orcish_boots","orcish_bracer_left",
    "orcish_towershield"};
#define ENDGAME_WEAR ((int)(sizeof(endgame_wear)/sizeof(endgame_wear[0])))
#define ENDGAME_WAIT_TICKS 200   /* the script's items are given in its first run; a slow first run is waited for */
/* the hands take a weapon or a shield only once the player's body is assembled (aw_inventory.c AW_InventoryCanEquip:
 * AW_ViewEquipmentReady). New Game's reset and Hors's race release the body's parts, and they load over the frames after
 * the script's first run: on the v0.0.72-dev6 image the gear went on in that tick, Sunder and the tower shield were
 * refused, and the body was assembled two frames later. The gear waits for the body, this many ticks at most; after
 * that it goes on as far as it can, and the refusals are printed */
#define ENDGAME_BODY_TICKS 600
int AW_MwscriptEndgameStart(void){
    int s;char name[64];
    endgame_row=-1;endgame_wait=0;endgame_body=0;
    if(!load())return 0;
    for(s=0;s<AW_MwvmScriptCount();s++){
        read_string(AW_MwvmScriptName(s),name,sizeof(name));
        if(same_id(name,"AW_EndgameStart")){endgame_row=s;return 1;}
    }
    return 0;
}
/* 1 when ID is carried (its catalogue spelling read first: a script's AddItem may spell it otherwise) */
static int endgame_carried(const char *id,aw_inventory_item_t *item){
    return AW_InventoryRead(id,item) && AW_StateGet(&aw_state,AW_ITEM,item->id)>0;
}
/* ID put on as the inventory window's E does (aw_inventory.c, dbg inventory equip): 1 when it is worn */
static int endgame_put_on(const char *id){
    aw_inventory_item_t item;
    if(!endgame_carried(id,&item) || !AW_InventoryCanEquip(&item))return 0;
    if(AW_InventoryEquipped(&aw_state,item.id))return 1;
    if(equip_script(&item,0))return 0;              /* PCSkipEquip: its script takes it, nothing is worn */
    if(!AW_InventoryEquip(&aw_state,&item))return 0;
    equip_script(&item,1);                          /* OnPCEquip 1 */
    return 1;
}
static void endgame_start(void){
    aw_inventory_item_t item;int i,carried,worn;
    if(new_game_pending)return;
    if(endgame_row>=0){
        AW_MwvmGlobalScriptSet(endgame_row,1);AW_MwvmStateChanged();
        Con_Printf("dbg aw nerevarine: AW_EndgameStart started (row %d): the main quest up to its last step, from the "
                   "game's records.\n",endgame_row);
        endgame_row=-1;endgame_wait=ENDGAME_WAIT_TICKS;return;
    }
    if(endgame_wait<=0)return;
    for(i=carried=0;i<ENDGAME_WEAR;i++)carried+=endgame_carried(endgame_wear[i],&item);
    if(carried<ENDGAME_WEAR && --endgame_wait>0)return;   /* not all of them given yet */
    if(!AW_ViewEquipmentReady() && ++endgame_body<ENDGAME_BODY_TICKS){endgame_wait=1;return;}   /* the body first */
    if(endgame_body>=ENDGAME_BODY_TICKS)
        Con_Printf("dbg aw nerevarine: the player's body not ready after %d ticks; a weapon or shield may be refused.\n",
                   endgame_body);
    endgame_wait=0;endgame_body=0;
    AW_CombatEquipmentStore();
    for(i=worn=0;i<ENDGAME_WEAR;i++){
        if(endgame_put_on(endgame_wear[i]))worn++;
        else Con_Printf("dbg aw nerevarine: %s not put on (not carried, or refused).\n",endgame_wear[i]);
    }
    AW_CombatEquipmentChanged();
    Con_Printf("dbg aw nerevarine: %d of %d worn, as the inventory window puts them on.\n",worn,ENDGAME_WEAR);
}
static void chargen_sync(void){
    int32_t story,script;int type=0;aw_mwcell_t c;
    if(chargen_global==-2){
        int g;chargen_global=-1;global_names_load();
        for(g=0;global_names && global_offsets && g<global_count;g++)
            if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],"CharGenState")){chargen_global=g;break;}
    }
    if(chargen_global<0)return;
    AW_MwvmGlobalName(chargen_global,&type);
    c.i=(int32_t)AW_MwvmGlobalBits(chargen_global);
    script=type==2?(int32_t)c.f:c.i;
    story=AW_StateGet(&aw_state,AW_GLOBAL,"CharGenState");
    if(story!=chargen_synced){
        if(script!=story){if(type==2)c.f=(float)story;else c.i=story;AW_MwvmGlobalSetBits(chargen_global,(uint32_t)c.i);}
    }else if(script!=story && AW_StateSet(&aw_state,AW_GLOBAL,"CharGenState",script))story=script;
    chargen_synced=story;
}
/* MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69: the time globals GameHour, DaysPassed, Day, Month and Year are the game clock's
 * (aw_clock.c: the days since the start and the time of day). Rule from OpenMW 0.51 apps/openmw/mwworld/
 * datetimemanager.cpp, read, not copied: advanceTime writes the five whenever the clock moves; updateGlobalFloat and
 * updateGlobalInt make a script's or the console's write of one of them the clock's (GameHour the hour of the day, below
 * 0 read as 0, past 24 the days after it: setHour; Day the day, past the month's end into the next months: setDay;
 * Month the month, past 11 into the next years, the day kept inside the month: setMonth; Year; DaysPassed). Here one
 * clock holds the date and the days passed, so a write of the date moves the days passed too (OpenMW keeps the two
 * apart), and the clock never goes before the game's start. Before, nothing wrote them: every script read the file's
 * start values for ever (GameHour 9), so lookoutScript's night check (GameHour 22 to 4) never passed and Fargoth never
 * walked to his stash; 28 scripts read GameHour, the werewolf changes and the Raven Rock colony nights among them.
 * Every tick, before any script runs (as chargen_sync): a global that differs from what the last sync wrote was written
 * by a script or the console and moves the clock; then the clock goes into the five, but only when its minute changed
 * since the last write (GameHour in whole minutes): a written value moves the state generation, so the quiet scripts
 * wake once a game minute (two seconds of play at the game's time scale 30), never every frame. One lookup of the five
 * names per file load; New Game and a loaded save write the clock in afresh (time_kept 0). */
#define TIME_GLOBALS 5
enum {TIME_HOUR,TIME_DAYS,TIME_DAY,TIME_MONTH,TIME_YEAR};
static const char *const time_names[TIME_GLOBALS]={"GameHour","DaysPassed","Day","Month","Year"};
static int time_global[TIME_GLOBALS]={-2,-2,-2,-2,-2};   /* the global's row; -2 not looked up yet, -1 none in the file */
static uint32_t time_written[TIME_GLOBALS];static int time_kept;static long time_minute=-1;
static unsigned long time_writes,time_moves;
static const int time_month_days[12]={31,28,31,30,31,30,31,31,30,31,30,31};
#define TIME_START_DAYS 227   /* 16 Last Seed (month 7 counted from 0) in the year 427: the clock's day 0 */
/* global G's value as a number, from its BITS (its type: a fraction or a whole number) */
static double time_value(int g,uint32_t bits){
    int type=0;aw_mwcell_t c;
    AW_MwvmGlobalName(g,&type);c.i=(int32_t)bits;
    return type==2?(double)c.f:(double)c.i;
}
static uint32_t time_bits(int g,double value){
    int type=0;aw_mwcell_t c;
    AW_MwvmGlobalName(g,&type);
    if(type==2)c.f=(float)value;else c.i=(int32_t)floor(value+0.5);
    return (uint32_t)c.i;
}
static long time_whole(double v){return (long)floor(v+0.5);}
/* the clock's day (0 = the game's start) of YEAR, MONTH (0..11), DAY (1..) */
static long time_date_days(long year,int month,int day){
    long d=(year-427)*365L-TIME_START_DAYS+day-1;int m;
    for(m=0;m<month;m++)d+=time_month_days[m];
    return d;
}
/* the days the writes CHANGED of the five (their values V) give, from the clock's DAYS: GameHour past 24 (the hour
 * itself goes in at once: *MS), DaysPassed, then the date (Year, Month, Day in that order, as OpenMW applies them) */
static long time_moved(const int changed[TIME_GLOBALS],const double v[TIME_GLOBALS],long days,int *ms){
    long d=days;
    if(changed[TIME_HOUR]){
        double h=v[TIME_HOUR]>0?v[TIME_HOUR]:0;long extra=(long)floor(h/24.0);
        h-=24.0*(double)extra;d+=extra;
        *ms=(int)(h*3600000.0);if(*ms>=86400000)*ms=86399999;
    }
    if(changed[TIME_DAYS])d=time_whole(v[TIME_DAYS])-time_whole(time_value(time_global[TIME_DAYS],
                                                                             AW_MwvmGlobalStart(time_global[TIME_DAYS])));
    if(changed[TIME_DAY] || changed[TIME_MONTH] || changed[TIME_YEAR]){
        long y=427,dd;int m=7,left=(int)(d+TIME_START_DAYS<0?0:(d+TIME_START_DAYS)%365);
        y+=(d+TIME_START_DAYS<0?0:(d+TIME_START_DAYS)/365);
        for(m=0;left>=time_month_days[m];m++)left-=time_month_days[m];
        dd=left+1;
        if(changed[TIME_YEAR])y=time_whole(v[TIME_YEAR]);
        if(changed[TIME_MONTH]){
            long mm=time_whole(v[TIME_MONTH]);if(mm<0)mm=0;
            y+=mm/12;m=(int)(mm%12);
            if(dd>time_month_days[m])dd=time_month_days[m];
        }
        if(changed[TIME_DAY]){
            dd=time_whole(v[TIME_DAY]);if(dd<1)dd=1;
            while(dd>time_month_days[m]){dd-=time_month_days[m];if(++m==12){m=0;y++;}}
        }
        d=time_date_days(y,m,(int)dd);
    }
    return d<0?0:d;
}
static void time_sync(void){
    int k,ms,days,year,month,day,hour,minute;long now;
    if(time_global[0]==-2){
        int g;global_names_load();
        for(k=0;k<TIME_GLOBALS;k++){
            time_global[k]=-1;
            for(g=0;global_names && global_offsets && g<global_count;g++)
                if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],time_names[k])){time_global[k]=g;break;}
        }
    }
    if(!AW_ClockEnsure())return;   /* then the clock's two values, two reads of the engine's state a frame */
    ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");days=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days");
    if(time_kept){   /* a script's or the console's writes since the last sync: the clock's */
        int changed[TIME_GLOBALS],any=0;double v[TIME_GLOBALS];
        for(k=0;k<TIME_GLOBALS;k++){
            uint32_t b=time_global[k]>=0?AW_MwvmGlobalBits(time_global[k]):0;
            changed[k]=time_global[k]>=0 && b!=time_written[k];
            v[k]=changed[k]?time_value(time_global[k],b):0;any|=changed[k];
        }
        if(any){
            long d=time_moved(changed,v,days,&ms);
            if(changed[TIME_HOUR])AW_ClockSetHour(ms/3600000.0);
            AW_ClockSetDays((int)d);
            time_moves++;
            ms=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms");days=AW_ClockDays();
        }
    }
    now=(long)days*1440L+ms/60000;
    if(time_kept && now==time_minute)return;
    AW_ClockDate(&year,&month,&day,&hour,&minute);
    for(k=0;k<TIME_GLOBALS;k++){
        double v;uint32_t bits;
        if(time_global[k]<0)continue;
        if(k==TIME_HOUR)v=(double)(ms/60000)/60.0;                 /* whole minutes */
        else if(k==TIME_DAYS)v=(double)time_whole(time_value(time_global[k],AW_MwvmGlobalStart(time_global[k])))+days;
        else if(k==TIME_DAY)v=day;
        else if(k==TIME_MONTH)v=month-1;                           /* the game counts its months from 0 */
        else v=year;
        bits=time_bits(time_global[k],v);
        if(AW_MwvmGlobalBits(time_global[k])!=bits){AW_MwvmGlobalSetBits(time_global[k],bits);time_writes++;}
        time_written[k]=bits;
    }
    time_minute=now;time_kept=1;
}
/* MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69: Main's first step. The game always runs its global script Main (OpenMW 0.51
 * mwscript/globalscripts.cpp addStartup; engine.cpp runs the global scripts on every frame of a game, the menus' test
 * being Main's own), and Main (Morrowind.esm) begins "if ( MenuMode == 0 ) Set Random100 to Random, 101": on every
 * frame outside the menus the global Random100 takes a new roll of 0 to 100 (miscextensions.cpp OpRandom). AmiWind
 * does Main's other steps with its own code (AW_MwvmNewGame, chargen_sync); this one was done nowhere, so Random100 read
 * its start value 0 for ever. Bloodmoon's totemScript, the one script of the three masters that reads it, takes
 * "bearchance" from it while the player sleeps and brings the bears only when it is 10 or less: in the original the roll
 * of the last frame before the rest window opened decides each sleep (11 in 101; the window is a menu, so no roll is
 * made while it is open), here they came at every sleep with the totem carried. Every tick, before any script runs (as
 * chargen_sync and time_sync do), the interpreter makes the roll from the scripts' own generator and leaves it out while
 * the scripts' MenuMode reads 1 (host_menu_mode: the rest window included); one lookup of the name per session. The
 * write wakes no quiet script (aw_mwvm.h AW_MwvmMainRoll); totemScript runs every frame (VOLATILE: GetPCSleep), so it
 * reads each roll. Cost: one roll and one store a frame. */
static int random100_global=-2;   /* the global's row; -2 not looked up yet, -1 none in the file */
static void random100_roll(void){
    if(random100_global==-2){
        int g;random100_global=-1;global_names_load();
        for(g=0;global_names && global_offsets && g<global_count;g++)
            if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],"Random100")){random100_global=g;break;}
    }
    if(random100_global>=0)AW_MwvmMainRoll(random100_global,101);
}
/* MAP-ORIGINAL-POI-66 stage 2: the explored land (aw_mapfog.c) opens around the player as they walk, the way OpenMW's
 * local map fog clears (localmap.cpp updatePlayer: every frame, 0.17 of a cell around the player); here once the player
 * has moved 128 source units, a few dozen bit tests. A place square shows once its spot is explored (aw_worldui.c).
 * Saved with the game (AWFG), cleared by New Game. */
/* AW-RECOVER test aid (dbg hosterror script, aw_loadfail.c sets it): called inside the frame's script step; NULL in play */
void (*aw_mwhost_step_error)(void);
static void map_visit(void){
    static int have;static float last_x,last_y;float source[3];
    if(!AW_WorldToSource(sv.name,sv_player->v.origin,source)){   /* an interior: its own room fog (stage 3) */
        static float room_x,room_y;   /* once the player has moved 32 units: 256 squares tested */
        if(sv.worldmodel && (fabsf(sv_player->v.origin[0]-room_x)>=32 || fabsf(sv_player->v.origin[1]-room_y)>=32 || !AW_MapFogRooms()) &&
           (room_x=sv_player->v.origin[0],room_y=sv_player->v.origin[1],1))AW_MapFogRoomReveal(sv.name,sv_player->v.origin[0],sv_player->v.origin[1],sv.worldmodel->mins,sv.worldmodel->maxs);
        return;
    }
    if(have && fabsf(source[0]-last_x)<128 && fabsf(source[1]-last_y)<128 && AW_MapFogCells())return;
    have=1;last_x=source[0];last_y=source[1];
    AW_MapFogReveal(source[0],source[1]);
}
/* a debug room's pause of the game's scripts (aw_cycleitems.c: the light test corridor); NULL = never */
int (*aw_mwscript_paused)(void);
/* --- dbg dbattack (DBG-DBATTACK-67; the maintainer's test of GETPCSLEEP-NOT-CARRIED-OUT-67): where the rest window
 * offers Rest, an 8-hour rest on which Tribunal's own dbAttackScript attacks for certain. Nothing is spawned by hand:
 * only the script's Random is made to give its lowest number for that one script while the rest passes (aw_mwvm.c
 * AW_MwvmForceRandom), so the script's own path runs: GetPCSleep 1 in the rest's frames (aw_wait.c AW_RestTick), its
 * roll, WakeUpPC, its PlaceAtPC of the assassin for the player's level, its DBAttack 1; the assassin's record decides
 * the fight. Every step is reported on the console by name and number, a failing one with FAILED and the reason; the
 * script's own exclusions (TR_dbAttack 50 or more, the Census and Excise Office, its odds spent after earlier attacks)
 * are reported as the step where it stopped. Not saved; the sure roll ends with the rest. */
int AW_PlayerInCombat(void);   /* aw_combat.c */
static struct {int state,script,frames,asleep;unsigned long wakes,places,rolls;double ended;} dbattack;
static int script_named(const char *want){
    int i,n=AW_MwvmScriptCount();char name[64];
    for(i=0;i<n;i++)if(read_string(AW_MwvmScriptName(i),name,sizeof(name)) && !Q_strcasecmp(name,(char *)want))return i;
    return -1;
}
static int global_named(const char *want,int32_t *value){
    int g,n=AW_MwvmGlobalCount(),type;char name[64];
    for(g=0;g<n;g++)
        if(read_string(AW_MwvmGlobalName(g,&type),name,sizeof(name)) && !Q_strcasecmp(name,(char *)want)){
            *value=AW_MwvmGlobalInt(g);return 1;
        }
    return 0;
}
static void dbattack_report(void){
    int i,found=0;int32_t v=0;
    for(i=1;i<sv.num_edicts;i++){
        edict_t *e=EDICT_NUM(i);eval_t *s;vec3_t d;
        if(e->free || !(s=field_source(e)) || !s->string || Q_strncasecmp(pr_strings+s->string,"db_assassin",11))continue;
        VectorSubtract(e->v.origin,sv_player->v.origin,d);
        Con_Printf("dbg dbattack: %s (%s) is here, %.0f game units from the player%s.\n",
                   e->v.netname?pr_strings+e->v.netname:"?",pr_strings+s->string,Length(d)*4,AW_ActorIsDead(e)?" (dead)":"");
        found++;
    }
    if(!found)Con_Printf("dbg dbattack: FAILED: no Dark Brotherhood assassin (db_assassin*) is in this map after the "
                         "script's PlaceAtPC (see the Place calls line of dbg mwscript status).\n");
    if(!global_named("dbattack",&v))Con_Printf("dbg dbattack: FAILED: the global DBAttack is not in this build.\n");
    else Con_Printf("dbg dbattack: the global DBAttack is %ld%s.\n",(long)v,v==1?", as the script sets it":
                    " (FAILED: the script sets it to 1)");
}
static void dbattack_tick(void){
    unsigned long woke,placed,rolls;
    if(!dbattack.state)return;
    if(!sv.active || !sv_player){AW_MwvmForceRandom(-1);dbattack.state=0;return;}
    if(dbattack.state==1){
        dbattack.frames++;
        if(AW_RestSleeping())dbattack.asleep++;
        if(*AW_WaitWindowName())return;            /* the rest still passes */
        AW_MwvmForceRandom(-1);
        woke=wakeups-dbattack.wakes;placed=places-dbattack.places;rolls=AW_MwvmStats()->forced_rolls-dbattack.rolls;
        Con_Printf("dbg dbattack: the rest ended after %d frames, %d of them asleep (GetPCSleep 1)%s.\n",dbattack.frames,
                   dbattack.asleep,dbattack.asleep?"":": FAILED, no frame of the scripts saw the sleep");
        Con_Printf("dbg dbattack: dbAttackScript made %lu sure roll(s); WakeUpPC %lu; places made %lu.\n",rolls,woke,placed);
        if(!rolls)Con_Printf("dbg dbattack: FAILED: dbAttackScript did not roll: it stops before its roll at TR_dbAttack 50 "
                             "or more and in the Census and Excise Office.\n");
        else if(!woke)Con_Printf("dbg dbattack: FAILED: the roll did not wake the player: the script's odds for this level "
                                 "are spent (each earlier attack takes 10 from them).\n");
        else if(!placed)Con_Printf("dbg dbattack: FAILED: the script's PlaceAtPC placed nobody (the assassin's record cannot "
                                   "be made in this build, or no free entity).\n");
        dbattack_report();
        dbattack.state=2;dbattack.ended=realtime;
        return;
    }
    /* the fight: the assassin's own behaviour, within 3 seconds of waking */
    if(AW_PlayerInCombat()){
        Con_Printf("dbg dbattack: the assassin attacks: the player is in a fight %.1f s after waking.\n",realtime-dbattack.ended);
        dbattack.state=0;
    }else if(realtime-dbattack.ended>3){
        Con_Printf("dbg dbattack: FAILED: no fight within 3 s of waking.\n");dbattack.state=0;
    }
}
static void dbattack_command(void){
    int s;
    if(!sv.active || !sv_player){Con_Printf("dbg dbattack: start the game first.\n");return;}
    if(!mwscript.value || !resident || !AW_MwvmScriptCount()){
        Con_Printf("dbg dbattack: FAILED: the game's compiled scripts are not running (dbg mwscript on).\n");return;}
    if((s=script_named("dbattackscript"))<0){
        Con_Printf("dbg dbattack: FAILED: Tribunal's dbAttackScript is not in this build (Tribunal is not among its masters).\n");
        return;
    }
    if(dbattack.state==1 || *AW_WaitWindowName()){Con_Printf("dbg dbattack: close the window first (a rest or wait is up).\n");return;}
    if(!AW_MwvmScriptRunning(s)){
        if(!AW_MwvmGlobalScriptSet(s,1)){Con_Printf("dbg dbattack: FAILED: dbAttackScript (script %d) could not be started.\n",s);return;}
        Con_Printf("dbg dbattack: dbAttackScript was not running (Tribunal's start, MarkTRStartScript, starts it): started.\n");
    }
    if(!AW_RestOpen(0)){
        Con_Printf("dbg dbattack: FAILED: the rest window does not open here (its line says why: water, the air, enemies "
                   "near, or resting not allowed yet).\n");
        return;
    }
    if(!AW_RestCanSleep()){
        AW_RestWake();
        Con_Printf("dbg dbattack: FAILED: sleeping is not allowed here (the window offers Wait only): go where Rest is offered.\n");
        return;
    }
    dbattack.script=s;dbattack.frames=dbattack.asleep=0;dbattack.wakes=wakeups;dbattack.places=places;
    dbattack.rolls=AW_MwvmStats()->forced_rolls;
    AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
    AW_MwvmForceRandom(s);
    if(!AW_RestStart(8)){
        AW_MwvmForceRandom(-1);AW_RestWake();Con_Printf("dbg dbattack: FAILED: the rest did not start.\n");return;}
    dbattack.state=1;
    Con_Printf("dbg dbattack: resting 8 hours with dbAttackScript's roll made sure (script %d).\n",s);
}
/* PLAZA-FABRICANTS-LIVE-AT-START-67: every server spawn is a new map for the scripts and the object state, the same
 * map's name too (sv_main.c SV_SpawnServer calls this beside AW_ActorsServerReset). The tick told a new map by its world
 * model and its name, and a spawn of the map already loaded (a teleport inside it, a "map" of its own name) gets the
 * same model slot back by name (model.c Mod_FindName): the edicts the spawn made again were never matched to their
 * references, the ones the world change list holds disabled or taken were not hidden (ledger_attach), and the scripts
 * stayed bound to the old edicts. A script's Disable of a reference already disabled changes nothing, so the Plaza's
 * four fabricants (4218689, 4218690, 4218692, 4218693, disabled by fab_attack_1 / fab_attack_2 until An Attack on
 * Mournhold) and Seyda Neen's Dreamer_Talker04, Dreamer_Talker05 and agronian guy (297837, 297840, 474443, disabled once
 * by Startup) stood drawn after such a spawn. A save's load (objects_import) and New Game cleared the map already, so
 * they attached; now every spawn does, as OpenMW 0.51 loads a cell from its references' enabled state each time. Cost:
 * the map's attach once per spawn, during its load, as any map change. Declared by its caller, not in a header. */
void AW_MwscriptServerReset(void);
unsigned long AW_MwscriptServerSpawns(void);
/* how often a map was spawned this session: the same name with another count is not the scene it was (aw_interact.c) */
unsigned long AW_MwscriptServerSpawns(void){return server_spawns;}
void AW_MwscriptServerReset(void){
    map_model=NULL;script_model=NULL;server_spawns++;
    AW_AreaLoopReset();   /* SOUND-MARKERS-58: no area source of the last map plays while the new one loads */
}
void AW_MwscriptTick(float dt){
    int k,n,i;vec3_t player;
    /* WEREWOLF-PLAYER-NO-ATTACK-73: WolfRun while the move's rule holds and the game runs (one compare out of the form) */
    wolf_run_tick(aw_move_werewolf && sv.active && cls.signon==SIGNONS && sv_player && !sv.paused && key_dest==key_game &&
                  !AW_ModalWorldFrozen() && AW_MoveWolfRun());
    /* no game running (a load, the main menu): a script's message box goes with it */
    if(!sv.active || cls.signon!=SIGNONS || !sv_player){AW_MsgBoxClear();return;}
    AW_SoulGemTick();   /* a soul gem's choice box answered (ENCHANTING-61; before the scripts take a box's button) */
    if(sv.worldmodel!=map_model || strcmp(sv.name,map_name)){
        map_model=sv.worldmodel;Q_strcpy_bounded(map_name,sv.name,sizeof(map_name));
        attached_map++;attach_objects();script_model=NULL;   /* the count first: what attach hides belongs to this map */
    }
    map_visit();
    if(poses_map!=attached_map){poses_map=attached_map;poses_attach();}   /* WORLD-OBJECT-STATE-NOT-SAVED-59 */
    if(!mwscript.value){AW_MsgBoxClear();AW_MusicAmbience(0);return;}
    /* LIGHTTEST-MAP-67: the light test corridor pauses them too (aw_cycleitems.c; aw_lighttest_scripts 1 runs them) */
    if(aw_mwscript_paused && aw_mwscript_paused()){AW_MsgBoxClear();AW_MusicAmbience(0);return;}
    {   /* ARRIVAL-LONG-FRAME-DEV6-59: the parts of a first tick that take long are named */
        double t0=Sys_FloatTime(),t1,t2;int was=resident!=NULL;
        if(!load())return;
        if(new_game_pending){
            /* NPC-STORY-DISABLED-AT-START-42: a new game began (AW_SaveReset). The scripts start from the game data
             * (a file loaded this tick already did; one kept from an earlier game is reset from the cleared list),
             * then the original's run-once new-game scripts start: Startup disables its story characters */
            new_game_pending=0;
            if(was)script_import(&aw_ledger);
            new_game_started=AW_MwvmNewGame();new_games++;
            new_game_weather();   /* CharGen's ChangeWeather, carried by AmiWind's own opening (v0.0.63) */
            new_game_controls();  /* and its control switches (OPENING-FIGHTING-ON-BEFORE-PAPERS-66) */
        }
        t1=Sys_FloatTime();
        chargen_sync();   /* OPENING-REGRESSION-64: before any script runs this tick */
        time_sync();      /* MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69: GameHour and the date are the clock's */
        random100_roll(); /* MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69: Main's roll, outside the menus */
        after_census_start();   /* DBG-HORS-AFTER-CENSUS-67: after the new game's own start, before the scripts run */
        endgame_start();        /* DBG-AW-ENDGAME-START-72: after it; the gear on a later tick, once its items are here */
        if(script_model!=map_model){script_model=map_model;attach_map();water_plane_apply();attaching=0;carried_sync();}
        t2=Sys_FloatTime();
        if(t2-t0>.3)Con_Printf("MWScript first tick: file %s %.0f ms, map attach %.0f ms.\n",was?"kept":"loaded",
                               (t1-t0)*1000,(t2-t1)*1000);
    }
    n=AW_MwvmInstanceCount();
    for(k=0;k<n;k++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(k);edict_t *e;
        if(!in || !(in->flags&AWI_USED) || in->entity<=0)continue;
        e=edict_of(in->entity);if(e && !e->free)AW_MwvmSetOrigin(k,e->v.origin);
    }
    /* loops end with their object's activation (OpenMW's LoopRemoveAtDistance); a live loop starts again when its
     * sample ends */
    for(i=0;i<LOOPS;i++){
        aw_mwvm_instance_t *in;
        if(loops[i].used && !loops[i].looping && realtime>=loops[i].until){
            /* a one-shot sound ended: GetSoundPlaying of its script reads 0 now, so the script runs again (a script
             * that only asks CellChanged and GetSoundPlaying is not run every frame: codegen.py) */
            loops[i].used=0;AW_MwvmWake(loops[i].instance);continue;
        }
        if(!loops[i].used || !loops[i].looping)continue;
        in=AW_MwvmInstance(loops[i].instance);
        if(!in || !(in->flags&AWI_USED) || !(in->flags&AWI_ACTIVE)){loop_stop(i);continue;}
        if(loops[i].area){
            /* SOUND-MARKERS-58: the mixer loops it; a loop on an actor or a moving object follows its edict */
            if(loops[i].entity>0 && loops[i].entity<sv.num_edicts){
                edict_t *e=EDICT_NUM(loops[i].entity);
                if(!e->free)AW_AreaLoopMove(AW_AREALOOP_SCRIPT(i),e->v.origin);
            }
            continue;
        }
        if(realtime>=loops[i].until){
            int instance=loops[i].instance,sound=loops[i].sound;float gain=loops[i].volume;
            loops[i].until=0;host_sound(instance,AW_MWVM_SELF,sound,AW_MWSND_LOOP,gain,1.0f);
        }
    }
    AW_MusicAmbience(ambience_playing());   /* one look at LOOPS slots a frame; the player acts only on a change */
    VectorCopy(sv_player->v.origin,player);
    player_cell_update();
    actors_from_fights();
    AW_EffectsBounded(aw_fx_bound.value>0);
    if(AW_EffectsCount()){   /* the player's active spell effects on the game clock (SPELL-EFFECTS-57) */
        aw_actor_t *p=player_record();
        if(p && AW_EffectsTick(p,dt)){player_store(p);AW_MwvmStateChanged();}
        npc_effects_tick(dt);   /* PLAYER-CASTING-59: the actors a spell landed on */
    }
    bound_actors_tick();   /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72: the other actors' bound items (after their effects' ends) */
    if(AW_SpellStoreCorprusCount())corprus_tick();   /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: Corprus worsens with time */
    if(AW_SpellStoreRegenCount())regen_tick(dt);     /* OWN-LIST-REGEN-NOT-ACTING-70: the own lists' regenerations */
    carried_tick(player);   /* the carried items' scripts (OnPCEquip, MWSCRIPT-GAP-FUNCTIONS-62) */
    {int sm,standing=0;   /* SUMMONED-CREATURES-62: nothing to look at without an effect or a summon */
     for(sm=0;sm<SUMMONS;sm++)standing+=summons[sm].used;
     if(standing || AW_EffectsCount()>0)summons_tick();
     if(standing)summons_fight(dt);}   /* v0.0.74: their summoners' foes (COMBAT-SUMMON-ALLY-62) */
    if(arrival_flash_until>0)arrival_flash_tick();   /* DIVINE-ALMSIVI-INTERVENTION-74: the look on arrival */
    pcadd_flush();   /* the items the player gained since the last frame: their scripts' OnPCAdd */
    removed_flush();   /* the items the player no longer carries: their carried scripts stop */
    carried_single();  /* ITEM-SCRIPT-RUNS-TWICE-72: no carried run beside the worn items' own instances */
    levelled_flush();   /* the actors levelled lists gave since the last frame: their records' scripts */
    {double t0=Sys_FloatTime();
     /* AW-RECOVER's test aid (dbg hosterror script, aw_loadfail.c): an error in a step of its own just before the tick,
      * counted as running as the tick is, so it leaves the step counted as a script's own error would */
     if(aw_mwhost_step_error){script_depth++;aw_mwhost_step_error();script_depth--;}
     script_depth++;AW_MwvmTick(dt,player);script_depth--;   /* SAVE-INSIDE-SCRIPT-STEP-66: a save asked for in here waits */
     if(Sys_FloatTime()-t0>.3)Con_Printf("MWScript tick: %.0f ms (scripts run this frame).\n",(Sys_FloatTime()-t0)*1000);}
    /* SOUND-MARKERS-58: the map's first tick has started its scripts' loops: the last map's samples this map does not
     * use are freed now, and every sample of this map's area sources is in memory */
    if(area_settle_pending){area_settle_pending=0;AW_AreaLoopSettle();}
    dbattack_tick();   /* DBG-DBATTACK-67: what this frame's scripts did with the debug rest */
    deleted_flush();   /* MWSCRIPT-SETDELETE-STOPS-66: the objects SetDelete took out: their scripts stop now */
    leave_now();   /* PositionCell: the actors moved to another place leave this map now */
    AW_ActorsPlacedTick(placed_spawn);   /* the actors scripts placed here come back (once a second; MWSCRIPT-PLACE-OBJECTS-62) */
    /* SCRIPTED-EVENT-FALLING-MAGE-61: actors held on an object a script removes fall once it is gone (aw_fall.c) */
    AW_FallTick(dt);
    AW_CrimeTick(dt);   /* CRIME-59: the guards' pursuit and arrest on sight, a jail waiting for its conversation to end */
    join_fights(dt);    /* COMBAT-ACTOR-VS-ACTOR-62: allies and guards join fights (OpenMW Actors::engageCombat) */
    fight_orders(dt);   /* MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68: the kept fight orders are taken up */
}
static void status_counts(void){
    const aw_mwvm_stats_t *s=AW_MwvmStats();int k,n=AW_MwvmInstanceCount(),attached=0,global=0,active=0,looping=0;
    if(!resident){Con_Printf("MWScript %s; file not loaded (%s).\n",mwscript.value?"on":"off",load_why);return;}
    for(k=0;k<n;k++){aw_mwvm_instance_t *in=AW_MwvmInstance(k);if(!in || !(in->flags&AWI_USED))continue;
        if(in->flags&AWI_GLOBAL)global++;else attached++;if(in->flags&AWI_ACTIVE)active++;}
    for(k=0;k<LOOPS;k++)looping+=loops[k].used;
    Con_Printf("MWScript %s: %d scripts, %lu bytes kept; map %s: %d objects (session: %lu by edict, %lu outdoor "
               "places, %lu room places, %lu not attached), %d global scripts, %d active, %d sounds\n",
               mwscript.value?"on":"off",AW_MwvmScriptCount(),resident_bytes,map_name,attached,attach_edicts,
               attach_places,attach_rooms,attach_refused,global,active,looping);
    /* ROOM-SHIFT-ACTOR-ANCHOR-72: the loaded room's frame and where the frames came from */
    Con_Printf("Room frame: shift %.2f %.2f %.2f (session: %lu rooms by the cell table, %lu by an edict, %lu by "
               "neither)\n",room_shift[0],room_shift[1],room_shift[2],frames_table,frames_edict,frames_none);
    /* SOUND-MARKERS-58: the area sounds the scripts and the lights started (dbg areasounds: what is mixed) */
    {const aw_arealoop_stats_t *a=AW_AreaLoopStats();
     Con_Printf("area sounds: %d sources on this map (%d scripts' loops, %d lights), %d animated objects' sound keys; "
                "session: %lu light sounds placed, %lu refused; %lu object sound keys placed, %lu refused\n",a->sources,
                a->scripts,a->lights,a->pulses,light_sounds_placed,light_sounds_refused,object_sounds_placed,
                object_sounds_refused);}
    Con_Printf("frames %lu runs %lu quiet-skips %lu far %lu deferred %lu ops %lu (max %lu a frame) aborted %lu not-yet calls %lu\n",
               s->frames,s->runs,s->skipped_quiet,s->skipped_far,s->deferred,s->ops,s->max_ops_frame,s->aborted,s->notyet_calls);
    /* EXPANSION-SCRIPT-LIMITS-66: the tables the build planned from the game against their use (the session's peaks) */
    {int pi,pc,pp,ppc,ui,uc,up,upc;
     AW_MwvmPlan(&pi,&pc,&pp,&ppc);AW_MwvmUsage(&ui,&uc,&up,&upc);
     Con_Printf("tables (planned by the build, %lu bytes): instances %d of %d, values %d of %d, parked objects %d of %d, "
                "parked values %d of %d; refused %lu/%lu/%lu/%lu\n",AW_MwvmTableBytes(),ui,pi,uc,pc,up,pp,upc,ppc,
                s->full_instances,s->full_cells,s->full_parked,s->full_park_cells);}
    /* MWSCRIPT-TICK-SHARE-66: where the scripts' time goes (whole ms; the share of all frames: chim spikes report) */
    Con_Printf("time: interpreter with its calls %ld ms, of it host calls %ld ms (%lu calls), %ld us a frame\n",
               (long)(s->tick_time*1000+.5),(long)(s->host_time*1000+.5),s->host_calls,
               s->frames?(long)(s->tick_time*1000000/s->frames+.5):0L);
    Con_Printf("SetDelete: %lu deleted, %lu undeleted, %lu refused (a full world change list)\n",objects_deleted,
               objects_undeleted,deleted_refused);
    /* MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69: the time globals the scripts read, from the clock */
    Con_Printf("time globals (the clock's): GameHour %.2f, Day %.0f, Month %.0f, Year %.0f, DaysPassed %.0f; %lu writes, "
               "%lu clock moves by a script or the console\n",
               time_global[TIME_HOUR]>=0?time_value(time_global[TIME_HOUR],AW_MwvmGlobalBits(time_global[TIME_HOUR])):-1.0,
               time_global[TIME_DAY]>=0?time_value(time_global[TIME_DAY],AW_MwvmGlobalBits(time_global[TIME_DAY])):-1.0,
               time_global[TIME_MONTH]>=0?time_value(time_global[TIME_MONTH],AW_MwvmGlobalBits(time_global[TIME_MONTH])):-1.0,
               time_global[TIME_YEAR]>=0?time_value(time_global[TIME_YEAR],AW_MwvmGlobalBits(time_global[TIME_YEAR])):-1.0,
               time_global[TIME_DAYS]>=0?time_value(time_global[TIME_DAYS],AW_MwvmGlobalBits(time_global[TIME_DAYS])):-1.0,
               time_writes,time_moves);
    /* MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69: Main's every-frame roll (random100_roll) */
    if(random100_global>=0)
        Con_Printf("Random100 (Main's roll outside the menus): %d, %lu rolls\n",
                   (int)AW_MwvmGlobalBits(random100_global),s->main_rolls);
    else Con_Printf("Random100 (Main's roll outside the menus): %s\n",
                    random100_global==-2?"not looked up yet":"no such global in the file");
    Con_Printf("new games %lu: %d run-once scripts started%s\n",new_games,new_game_started,
               new_game_pending?" (one pending)":"");
    Con_Printf("actors enabled in a loaded area: %lu (an edict of this map shown again, or a kept actor spawned at once)\n",
               actors_enabled);
    Con_Printf("Say: %lu started, %lu not started (no actor, voice or sample); last on entity %d, %.1f s\n",
               says_started,says_missed,say_last_entity,say_last_seconds);
    Con_Printf("Say from an object with no entity of its own (a door, scenery), at its place: %lu\n",says_placed);
    AW_FallStatus();
    {/* the import route: the not-yet functions this session called most (by function number) */
     int top[8],ntop=0,f,i,j;char name[32];
     for(f=0;f<AWM_FUNCTIONS;f++){
         unsigned long c=AW_MwvmFunctionCalls(f);
         if(!c)continue;
         for(i=0;i<ntop && AW_MwvmFunctionCalls(top[i])>=c;i++);
         if(i==8)continue;
         if(ntop<8)ntop++;
         for(j=ntop-1;j>i;j--)top[j]=top[j-1];
         top[i]=f;
     }
     Con_Printf("not yet, most called:");
     for(i=0;i<ntop;i++){
         if(!read_string(AW_MwvmFunctionName(top[i]),name,sizeof(name)))strcpy(name,"?");
         Con_Printf(" %s %lu",name,AW_MwvmFunctionCalls(top[i]));
     }
     Con_Printf("%s; player cell %d %d %d; player moves %lu (%lu not possible); AI package queries %lu%s; outdoor "
                "grid steps %lu\n",ntop?"":" none",pc_kind,pc_x,pc_y,player_moves,player_moves_refused,ai_queries,
                aw_mwscript_ai_package?"":" (no ambient tables)",AW_MwvmStats()->cell_steps);}
    {int i,disabled=0,locks=0;
     for(i=0;i<object_count;i++){disabled+=objects[i].disabled;locks+=objects[i].lock_set;}
     Con_Printf("object state: %d disabled, %d locks set (%d of %d kept; %lu hidden, %lu over the table); uses taken by "
                "OnActivate %lu, Activate %lu; OnPCAdd set %lu on a taken placement, %lu on a carried item, %lu on a "
                "worn item's own\n",disabled,locks,object_count,OBJECTS,objects_hidden,objects_full,intercepted,activated,
                pcadd_placed,pcadd_carried,pcadd_own);
     Con_Printf("carried item scripts: %lu started, %lu stopped (%lu beside a worn item's own), %lu inventory checks (%lu "
                "after more gains in a frame than the queue holds); levelled actors' scripts: %lu attached, %lu refused; "
                "PlayBink %lu played, %lu absent\n",carried_started,carried_stopped,carried_doubles,carried_syncs,
                pcadd_overflows,levelled_attached,levelled_refused,binks,binks_missed);
     Con_Printf("held item scripts: %d attached on this map (at most %d), %lu attached, %lu no longer held, %lu over "
                "the limit\n",held_attached_now,HELD_MAX,held_attached,held_absent,held_over);
     Con_Printf("HitOnMe: %lu weapon blows kept (%d of %d rows held, %d bytes), %lu by NPCs not kept; %lu reads, %lu "
                "matched\n",hits_kept,AW_CombatLastHitCount(),AW_COMBAT_LAST_HITS,
                (int)(AW_COMBAT_LAST_HITS*2*sizeof(unsigned long)),hits_npc,hits_read,hits_matched);
     Con_Printf("OnPCHitMe: %lu of the player's blows and harmful spells at an actor, %lu set the variable of its "
                "script (%d scripts looked up, %lu with no variable names in the file)\n",pchit_blows,pchit_set,
                pchit_count,pchit_unnamed);
     Con_Printf("region weather by scripts: %lu ChangeWeather and ModRegion calls kept, %lu refused (%d bytes)\n",
                weather_calls,weather_refused,(int)sizeof(aw_weather_script_t));
     /* GETWATERLEVEL-COLUMN-NOT-ROOM-67: the room's water as the scripts read it */
     if(!water_table)Con_Printf("room water: the script file has no water rows: GetWaterLevel reads the player's column "
                                "(%lu reads)\n",water_column_reads);
     else if(!map_room)Con_Printf("room water: outdoors, GetWaterLevel reads 0; %lu reads; rooms with water %lu, "
                                  "without %lu\n",water_reads,water_rooms_found,water_rooms_dry);
     else if(room_water)Con_Printf("room water: room %ld, level %.1f (its record %.1f); %lu reads; rooms with water %lu, "
                                   "without %lu\n",map_room,room_water_level,room_water_record,water_reads,
                                   water_rooms_found,water_rooms_dry);
     else Con_Printf("room water: room %ld has no water: GetWaterLevel reads the lowest float; %lu reads; rooms with "
                     "water %lu, without %lu\n",map_room,water_reads,water_rooms_found,water_rooms_dry);
     /* MWSCRIPT-WATER-LEVEL-STATIC-67: the levels set by the scripts, and the plane */
     Con_Printf("water levels by scripts: %lu SetWaterLevel and ModWaterLevel calls, %lu outdoors (nothing), %lu in a "
                "room without water (nothing), %lu levels read back from the saved changes, %lu not kept (the change "
                "list full)\n",water_sets,water_refused_outside,water_refused_dry,water_restored,water_fact_full);
     AW_WaterPlaneStatus();}
    AW_MwscriptLedgerStatus();
    {const aw_actorstate_stats_t *a=AW_ActorStateStats();
     Con_Printf("actor record: %d actors, %lu bytes kept; calls %lu (%lu with no actor), records made %lu, changed %lu, "
                "dropped %lu, full %lu, disk reads %lu (%d ms of disk wait in all); combat started %lu stopped %lu (%lu by "
                "a Disable); wanders %lu; killed by a script's health %lu\n",AW_ActorCount(),
                AW_ActorStateResident(),actor_calls,actor_misses,a->created,a->changed,a->evicted,a->full,a->reads,
                (int)(actor_wait*1000),
                combat_starts,combat_stops,disabled_fights_ended,wanders,script_deaths);
     /* MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68: the orders on the records (the waiting ones: no fight slot holds them) */
     Con_Printf("fight orders: %d on the actors' records; this session %lu kept without a fight starting, %lu taken up "
                "later, %lu ended unfought (no fight sheet, or the target died)\n",AW_ActorOrderCount(),orders_kept,
                orders_taken,orders_dropped);}
    /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 */
    Con_Printf("Calm: fights stopped %lu, fight orders ended %lu, join checks passed over %lu\n",calm_stops,calm_orders,
               calm_joins);
    /* REST-HOURS-NPC-EFFECTS-NOT-RUN-75 */
    Con_Printf("Hours passed: %lu hour steps, others' effects aged %lu times, %lu beyond the processing range\n",
               rest_passes,rest_aged,rest_far);
    Con_Printf("player standing: crime level %d, reputation %d; calls %lu (%lu not carried out)%s; PlayGroup %lu "
               "(%lu with no skeletal actor or group); topics added %lu (of %d, %d bytes kept); cures cast %lu; spell effects "
               "landed %lu, active %d, refused %lu; ForceGreeting %lu (%lu not possible); Rotate %lu (%lu with no entity); AITravel %lu (%lu not possible); AIFollow %lu (%lu not possible); Position %lu (%lu not possible)\n",
               AW_StandingCrime(),AW_StandingReputation(),standing_calls,standing_misses,
               AW_StandingFull()?"; faction table full":"",anim_plays,anim_misses,topics_added,topic_rows,topic_bytes,cures,
               effects_cast,AW_EffectsCount(),AW_EffectsRefused(),greetings,greetings_missed,rotations,rotations_missed,travels,travels_refused,follows,follows_refused,positions,positions_refused);
    {unsigned long pc[4];AW_ObjPoseCounts(pc);   /* MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68 */
     Con_Printf("PlayGroup on placed objects: %lu taken (%lu rows in the pose table, %lu end poses put in place, %lu "
                "calls with no row)\n",pose_plays,pc[0],pc[2],pc[3]);}
    {unsigned long tc[AW_TRACKPLAY_COUNTS];AW_TrackCounts(tc);   /* ENDGAME-CHAMBER-COLLAPSE-63 */
     Con_Printf("PlayGroup on animated objects: %lu played (this room: %lu objects, %lu parts; %lu sound keys played, "
                "%lu shown at their last frame on a load, %lu calls not theirs, %lu parts past the table, %lu moves of "
                "solid parts)\n",track_plays,tc[0],tc[1],tc[4],tc[5],tc[3],tc[6],tc[7]);}
    Con_Printf("ForceGreeting: %lu opened past the talk rule (a fighting or knocked person); not possible: %lu held back "
               "from a werewolf player, %lu with no row in the dialogue table (creatures)\n",greetings_forced,
               greetings_werewolf,greetings_norow);
    Con_Printf("PositionCell: %lu moved here, %lu to another place, %lu not possible; arrivals spawned %lu (%lu with no "
               "entity to spawn); %d leaving\n",poscells,poscells_away,poscells_refused,visitors_spawned,visitors_no_text,
               leaving_count);
    Con_Printf("Place calls: %lu made (%lu kept for another place), %lu not possible; placed actors spawned %lu (%lu with "
               "no entity to spawn), of them objects %lu, points %lu; deleted for good %lu; rest creatures %lu (%lu none)\n",
               places,places_away,places_refused,placed_spawned,placed_no_text,placed_objects,placed_points,placed_gones,
               rest_creatures,rest_creatures_none);
    AW_ActorsPlacedStatus();
    {int sm,alive=0;for(sm=0;sm<SUMMONS;sm++)alive+=summons[sm].used;
     Con_Printf("Summoned creatures: %d now; %lu called up, %lu back by the player, %lu ended with their effect, %lu died, "
                "%lu with no creature (%d summoning settings read)\n",alive,summons_made,summons_back,summons_ended,
                summons_died,summons_no_creature,summon_id_count<0?0:summon_id_count);
     /* v0.0.74 (COMBAT-SUMMON-ALLY-62) */
     Con_Printf("Summons' foes: %lu taken at once (their summoner's hit attempt), %lu on sight (one their summoner "
                "fights); called up by NPCs %lu; your friendly hits %lu, turned on you %lu; your hit attempt record %s\n",
                summon_foes_at_once,summon_foes_on_sight,summons_npc,summon_friendly_hits,summon_friendly_turns,
                summon_player_hit?"set":"empty");}
    /* GUARDS-FIGHT-EACH-OTHER-65 */
    {int fk,kept=0;for(fk=0;fk<AW_SUMMON_FOLLOWERS_KEPT;fk++)kept+=follower_hits[fk].ref!=0;
     Con_Printf("Fights joined: %lu by an ally's side, %lu by a guard against a fighting creature or werewolf; your "
                "friendly hits on your followers %lu, turned on you %lu (%d counts kept of %d)\n",joins_allies,
                joins_guards,follower_friendly_hits,follower_friendly_turns,kept,AW_SUMMON_FOLLOWERS_KEPT);}
    Con_Printf("AIFollowCell %lu (%lu not possible), AIEscort and AIEscortCell %lu (%lu not possible); followers through "
               "a door with the player %lu (%lu could not come: no entity, no row or no spawn)\n",cell_follows,
               cell_follows_refused,escorts,escorts_refused,crossed,crossed_lost);
    Con_Printf("Angles, moves, SetAtStart and SetDelete %lu (%lu with no entity or axis); GetDetected %lu (%lu detected), GetLOS "
               "%lu; knockdowns read %lu; WakeUpPC %lu\n",transforms,transforms_missed,detections,detections_yes,
               sightings,knockouts,wakeups);
    Con_Printf("Scripted movers (placements without an entity, WORLD-BUTTONS-62): %d in the table, %d away from their "
               "start, %lu moves and returns\n",AW_MoverCount(),AW_MoverMoved(),mover_moves);
    /* MWSCRIPT-ROTATE-PLACED-ITEM-72, MWSCRIPT-SOUND-NO-ENTITY-72 */
    Con_Printf("Placed items turned by a script's Rotate: %lu; script sounds: %lu played, %lu of them at a placement "
               "without an entity, %lu not played (no place, no sample)\n",placed_turns,sounds_played,sounds_placed,
               sounds_missed);
    Con_Printf("Werewolf sounds (WolfEquip, WolfSwing, WolfHit, WolfRun): %lu asked, %lu played\n",wolf_sounds_asked,
               wolf_sounds_played);   /* WEREWOLF-PLAYER-NO-ATTACK-73 */
    {int AW_MoverAdoptedCounts(unsigned long out[4]);unsigned long ad[4];AW_MoverAdoptedCounts(ad);
     /* MWSCRIPT-ROTATE-NO-ENTITY-59, MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 (v0.0.70) */
     Con_Printf("Room placements a script names that no table lists: %lu movers now (%lu made, %lu refused: full, %lu "
                "dropped at a map change); actors carried by a moving one %lu; hurt by one they stand on or touch %lu\n",
                ad[0],ad[1],ad[2],ad[3],carried_standing,placement_hurts);}
    Con_Printf("Fades %lu (black now %.2f); ForceSneak and ClearForceSneak %lu (%lu not kept), the player forced %d; "
               "resistances read or changed %lu (%lu with no actor or no room); soul gem calls %lu; the player hurt standing "
               "on an object %lu frames; Drop %lu; Resurrect %lu (%lu not possible); OnPCEquip set %lu, PCSkipEquip took %lu, "
               "carried scripts not run %lu\n",fades,(double)V_ScreenFadeLevel(),
               forced_calls,forced_refused,aw_move_force_sneak,resist_calls,resist_refused,gem_calls,hurts,drops,
               resurrections,resurrect_refused,equip_reactions,equip_skipped,carried_refused);
    Con_Printf("Items whose script read OnPCEquip 0 as they left a slot (another item into it, a turn, a drop) %lu; "
               "books and scrolls used from the inventory with a script %lu, the use taken by its script %lu\n",
               slot_left_resets,books_used,books_taken);   /* SCRIPTED-ITEMS-IN-PLAY-70 */
    {   /* MWSCRIPT-PLAYER-CONTROL-62: the switches a script turned off now, by name */
        char off[160];int b;off[0]=0;
        for(b=1;b<=AW_CONTROL_LEVITATION;b<<=1)if(!AW_ControlAllowed(b)){
            if(off[0])strncat(off,", ",sizeof(off)-strlen(off)-1);
            strncat(off,AW_ControlName(b),sizeof(off)-strlen(off)-1);}
        Con_Printf("Control switches: %lu calls (%lu not kept); off now: %s; a new game's carried switches set %lu "
                   "times (%lu not: no opening at its start)\n",control_calls,control_refused,off[0]?off:"none",
                   new_game_switches,new_game_switches_skipped);
    }
}
/* "aw_mwscript_status [on|off|about]" (dbg mwscript [on|off], dbg mwscript status; DBG-MWSCRIPT-SILENT-56): the
 * switch answers in the console what it does, whether id1/mwscript.awm was loaded (scripts, bytes, its format) and
 * the counts. Switching on reads the file at once (no map needed), so the answer is never "nothing happened". */
/* the debug call's helpers: a string's index in the file (a scan of STRS on disk, without case), the known topics */
static int find_string(char *text){
    FILE *f=NULL;uint32_t off,rows,bytes,i;long base;char s[64];int found=-1;
    if(!AW_MwvmSection("STRS",&off,&rows,&bytes) || COM_FOpenFile(FILE_NAME,&f)<=0 || !f){if(f)fclose(f);return -1;}
    base=ftell(f);
    for(i=0;i<rows && found<0;i++)if(read_string_from(f,base,(int)i,s,sizeof(s)) && !Q_strcasecmp(s,text))found=(int)i;
    fclose(f);return found;
}
static int topics_known(void){int i,n=0;for(i=0;i<topic_rows;i++)n+=AW_MwscriptTopicKnown(i);return n;}
/* ACTOR-STATS-ALL-61: "aw_mwscript_status stats [on|off|ID]" (dbg mwscript stats): the area stats switch, or one
 * being's stats (the actor of record ID, else the one under the crosshair): what its record type holds, every stat by
 * the read rules, its spell rows, and its live record; then where the records came from and the last area load's fill */
static void stats_readout(void){
    char id[64];int argi,k,n=0,sp[AWS_SPELLS];edict_t *e=NULL;eval_t *v;aw_stat_block_t b;unsigned long c[3],m[2];
    int made,blocks;float ms;uint32_t ref=0;char line[1024];
    id[0]=0;
    if(Cmd_Argc()==3 && (!Q_strcasecmp(Cmd_Argv(2),"on") || !Q_strcasecmp(Cmd_Argv(2),"off"))){
        AW_ActorStatsSwitch(!Q_strcasecmp(Cmd_Argv(2),"on"));
        Con_Printf("dbg mwscript stats: area stats %s (new records; off: the actor table's rows)\n",
                   AW_ActorStatsSwitch(-1)?"on":"off");
        return;
    }
    for(argi=2;argi<Cmd_Argc();argi++){if(argi>2)strncat(id," ",sizeof(id)-strlen(id)-1);strncat(id,Cmd_Argv(argi),sizeof(id)-strlen(id)-1);}
    if(id[0]){
        for(argi=1;argi<sv.num_edicts && !e;argi++){
            edict_t *x=EDICT_NUM(argi);
            if(!x->free && (v=field_source(x))!=NULL && v->string && !Q_strcasecmp(pr_strings+v->string,id))e=x;
        }
    }else if(sv_player)e=AW_NPCTarget(sv_player,sv_player->v.v_angle);
    if(e && (v=field_source(e))!=NULL && v->string){strncpy(id,pr_strings+v->string,sizeof(id)-1);id[sizeof(id)-1]=0;}
    if(e && (v=field_ref(e))!=NULL && v->_float>0)ref=(uint32_t)v->_float;
    if(!id[0]){Con_Printf("dbg mwscript stats ID: no actor of that id here, and none under the crosshair\n");return;}
    if(!AW_AreaActorStats(ref,AW_StatIdHash(id),&b)){
        Con_Printf("dbg mwscript stats %s (ref %lu): not in the loaded areas' stats (the actor table's row is used)\n",
                   id,(unsigned long)ref);
    }else{
        static const char *const kinds[3]={"NPC with stored stats","auto-calculated NPC","creature"};
        Con_Printf("dbg mwscript stats %s (ref %lu): %s, present mask %u, level %d\n",id,(unsigned long)ref,
                   b.kind<3?kinds[b.kind]:"?",b.mask,b.level);
        line[0]=0;
        for(k=0;k<AWS_STATS;k++){
            const char *name=AW_StatName(k);char one[48];
            if(!name[0])continue;
            sprintf(one," %s%s=%d",AW_StatHas(&b,k)?"":"~",name,AW_StatRead(&b,k));
            if(strlen(line)+strlen(one)>=sizeof(line)-1){Con_Printf("  record:%s\n",line);line[0]=0;}
            strcat(line,one);
        }
        if(line[0])Con_Printf("  record:%s\n",line);
        n=AW_StatSpells(&b,sp,AWS_SPELLS);
        line[0]=0;
        for(k=0;k<n && strlen(line)<sizeof(line)-8;k++)sprintf(line+strlen(line)," %d",sp[k]);
        Con_Printf("  spells and abilities (ASPT rows, %d of them the race's):%s\n",b.race_spells,n?line:" none");
    }
    if(ref && AW_MwscriptActors()){
        aw_actor_t *a=AW_ActorGet(ref,AW_ACTOR_NONE,0);
        if(a){
            line[0]=0;
            for(k=0;k<AWA_STATS-2;k++)sprintf(line+strlen(line)," %d",(int)AW_ActorStat(a,k));
            Con_Printf("  live record (attributes, skills, health, magicka, fatigue, level, hello, fight, flee, alarm, "
                       "disposition):%s\n",line);
        }else Con_Printf("  live record: none yet\n");
    }
    AW_AreaActorStatsCounts(c);AW_ActorStatsCounts(m);AW_AreaActorFill(&made,&blocks,&ms);
    Con_Printf("  area stats %s; found direct %lu, by id %lu, not found %lu; records from area stats %lu, from the "
               "actor table %lu; combat sheets from the stats %lu; last area load: %d of %d records, load step %.2f ms, "
               "worst staggered frame %.2f ms\n",AW_ActorStatsSwitch(-1)?"on":"off",c[0],c[1],c[2],m[0],m[1],
               combat_sheets_from_stats,made,blocks,ms,AW_AreaActorFillWorstFrame());
#ifdef AW_COMBAT_EFFECT_MAGNITUDE
    if(ref && AW_MwscriptActors()){
        aw_actor_t *a=AW_ActorGet(ref,AW_ACTOR_NONE,0);unsigned long pc[3];
        AW_ActorPassiveCounts(pc);
        Con_Printf("  resistance to normal weapons from its abilities: %.0f (weakness %.0f); ability lists read %lu, "
                   "answers from a kept list %lu, asked one by one %lu\n",
                   a?AW_ActorPassiveMagnitude(a,AW_EFFECT_RESIST_NORMAL_WEAPONS):0.0f,
                   a?AW_ActorPassiveMagnitude(a,AW_EFFECT_WEAKNESS_NORMAL_WEAPONS):0.0f,pc[0],pc[1],pc[2]);
    }
#endif
}
/* "aw_mwscript_status werewolf [on|off]" (dbg werewolf, WEREWOLF-BODY-63, v0.0.68): on runs the console's
 * BecomeWerewolf (the werewolf's settings read from the compiled file, console_werewolf), off the compiled
 * UndoWerewolf's host call: the one change of every route (were_player_change). Then, and alone, the status: the form,
 * the last change by number, the look and its sets (aw_view.c AW_ViewWerewolfStatus). */
static void console_werewolf(int k,int who,int command,const char *target,char *answer,int capacity);
static void werewolf_status(void){
    int i,npcs=were_npc_n;
    Con_Printf("Werewolf form: %s; werewolf kills %d; his own stats kept: %s; NPCs a script turned: %d of %d at most "
               "(%lu let go for room); changes %lu.\n",were.player?"the player is a werewolf":"the player is himself",
               were.kills,were.kept?"yes":"no",npcs,WERE_NPCS,were_npc_dropped,were_calls);
    /* NPC-WEREWOLF-NO-MODEL-66: their references (those on this map, drawn as the werewolf, are listed by the view) */
    if(npcs){
        Con_Printf("  turned NPCs' references:");
        for(i=0;i<npcs && i<24;i++)Con_Printf(" %lu",(unsigned long)were_npc[i]);
        Con_Printf("%s\n",npcs>24?" ...":"");
    }
    if(were_last.changed)
        Con_Printf("  the last change: %d slots taken off, the robe added %d, worn %d, taken away %d; %d temporary effects "
                   "ended; stats %s%s\n",were_last.taken_off,were_last.robe_added,were_last.robe_worn,
                   were_last.robe_removed,were_last.purged,were_last.stats==1?"kept and the werewolf's set":
                   were_last.stats==2?"given back":"not changed (no player record)",
                   were_robes_missing?"; the robe is not in this game's data":"");
    /* WEREWOLF-TRANSFORM-RULES-PARTIAL-68: the health, the modifiers set aside or given back, the witnesses */
    if(were_last.changed && were_last.stats)
        Con_Printf("  health %.0f -> %.0f (fWereWolfHealth x%g); %d attribute modifiers %s; witnesses: %s\n",
                   (double)were_last.health_before,(double)were_last.health_after,(double)aw_were_health_mult,
                   were_last.mods_cleared,were_last.stats==1?"set aside (the werewolf's values stand)":"given back",
                   were_seen_last==2?"seen and reported (PCKnownWerewolf 1, bounty)":
                   were_seen_last==1?"seen (PCKnownWerewolf 1)":"nobody saw it");
    /* NPC-WEREWOLF-FIGHTS-ARMED-68, WEREWOLF-RACE-SCALE-68: the claws' multiplier now, and the records whose race was read */
    Con_Printf("  claws: x%.0f (%s); the turned NPCs' races: %d records read (%lu reads)\n",(double)were_claw_mult(),
               claw_global>=0?"the global WerewolfClawMult":"no such global in the scripts: the original's default",
               race_rows_n,race_row_reads);
    AW_ViewWerewolfStatus();
}
static void werewolf_command(void){
    char *w=Cmd_Argc()>2?Cmd_Argv(2):"";static char answer[512];
    answer[0]=0;
    if(!Q_strcasecmp(w,"on"))console_werewolf(-1,AW_MWVM_PLAYER,AW_MWCON_BECOMEWEREWOLF,"",answer,sizeof(answer));
    else if(!Q_strcasecmp(w,"off")){
        aw_mwcell_t numbers[1],result;unsigned char strings[2]={0,0};int was=were.player;
        numbers[0].i=0;result.i=0;
        host_call(-1,AW_MWVM_PLAYER,AWF_UNDOWEREWOLF,numbers,0,strings,0,&result);
        Q_snprintf(answer,sizeof(answer),"UndoWerewolf: %s\n",!was?"the player is not a werewolf.":
                   "the player is himself again: his own attributes and skills back, the werewolf robe taken off and "
                   "away; his other items stay in the inventory, taken off (the original puts nothing back on).");
    }else if(w[0]){
        Con_Printf("dbg werewolf [on / off]: on and off run the script's BecomeWerewolf and UndoWerewolf; alone: the status.\n");
        return;
    }
    if(answer[0]){AW_DebugUse(AW_DEBUG_USE_STATS);Con_Printf("%s",answer);}   /* SAVE-ANCESTRY-75: the debug-use mark */
    werewolf_status();
}
/* DBG-QUEST-STAGES-69 (aw_questdbg.c, dbg quest): the quests the compiled scripts keep a stage for (the JRNL topics:
 * every journal quest a script or a dialogue result names), one's id and kept index (GetJournalIndex), and a stage set
 * as a script's Journal (ADVANCE 1: the dated entry, the notice, never lower) or SetJournalIndex (0: the index alone)
 * does, through the same host_journal_set the scripts and the console's Journal line use */
int AW_MwscriptQuestCount(void){return load() && topic_names && topic_offsets?AW_MwvmTopicCount():0;}
const char *AW_MwscriptQuestId(int i){
    return topic_names && topic_offsets && i>=0 && i<AW_MwvmTopicCount()?topic_names+topic_offsets[i]:"";
}
int32_t AW_MwscriptQuestIndex(int i){return host_journal_get(i);}
void AW_MwscriptQuestSet(int i,int32_t index,int advance){host_journal_set(i,index,advance);AW_MwvmStateChanged();}
/* DBG-GLOBAL-READOUT-73: "aw_mwscript_status global NAME [NAME ...]" (dbg mwscript global): each global by its id, as
 * the scripts read it, from the interpreter's own table (its 32 bits, AW_MwvmGlobalBits, read by its type: the GLOB
 * row's short, long or float), one line each: "dbg mwscript global: NAME = VALUE (TYPE; its start in the game data)",
 * or "(TYPE; START at the start in the game data)" when it moved; the name as the game data writes it; a name that is
 * no global gets "NAME: no such global". A float is written with integers (no float formatting in a readout,
 * ENGINE-FPU-UNIMPL-31): three places at most, trailing zeros left out; past a million its whole part, past four
 * billion "past 4000000000". Nothing resident: the names are the ones Show and getglobal use (global_names_load, read
 * once a file). Before it no command printed a global with its type and its start, so no session could show the
 * global Random100 rolled outside the menus (MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69). */
static void global_number(int type,uint32_t bits,char *out,int size){
    aw_mwcell_t c;float v;int neg;unsigned long n;char *z;
    c.i=(int32_t)bits;
    if(type!=2){Q_snprintf(out,size,"%ld",(long)c.i);return;}
    v=c.f;
    if(v!=v){Q_snprintf(out,size,"not a number");return;}
    neg=v<0;if(neg)v=-v;
    if(v>=4000000000.0f){Q_snprintf(out,size,"%spast 4000000000",neg?"-":"");return;}
    if(v>=1000000.0f){n=(unsigned long)v;Q_snprintf(out,size,"%s%lu",neg && n?"-":"",n);return;}
    n=(unsigned long)(v*1000.0f+0.5f);
    Q_snprintf(out,size,"%s%lu.%03lu",neg && n?"-":"",n/1000,n%1000);
    for(z=out+strlen(out)-1;*z=='0';z--)*z=0;   /* "13.500" -> "13.5", "30.000" -> "30." -> "30" */
    if(*z=='.')*z=0;
}
static void global_readout(void){
    static const char *const type_word[3]={"short","long","float"};
    int i,g,found,type;char now[40],start[40];
    if(Cmd_Argc()<3){
        Con_Printf("dbg mwscript global NAME [NAME ...]: each global's value and type (short, long, float) as the "
                   "scripts read it, and whether it moved from its start in the game data\n");
        return;
    }
    if(!load()){Con_Printf("dbg mwscript global: the scripts are not loaded\n");return;}
    global_names_load();
    for(i=2;i<Cmd_Argc();i++){
        for(found=-1,g=0;global_names && global_offsets && g<global_count && found<0;g++)
            if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],Cmd_Argv(i)))found=g;
        if(found<0){Con_Printf("dbg mwscript global: %s: no such global\n",Cmd_Argv(i));continue;}
        type=0;AW_MwvmGlobalName(found,&type);
        if(type<0 || type>2)type=1;
        global_number(type,AW_MwvmGlobalBits(found),now,sizeof(now));
        if(AW_MwvmGlobalBits(found)==AW_MwvmGlobalStart(found))
            Con_Printf("dbg mwscript global: %s = %s (%s; its start in the game data)\n",
                       global_names+global_offsets[found],now,type_word[type]);
        else{
            global_number(type,AW_MwvmGlobalStart(found),start,sizeof(start));
            Con_Printf("dbg mwscript global: %s = %s (%s; %s at the start in the game data)\n",
                       global_names+global_offsets[found],now,type_word[type],start);
        }
    }
}
static void status(void){
    char *a=Cmd_Argc()>1?Cmd_Argv(1):"";int k,on=-1;
    if(!Q_strcasecmp(a,"werewolf")){werewolf_command();return;}   /* dbg werewolf (WEREWOLF-BODY-63) */
    if(!Q_strcasecmp(a,"quest")){AW_QuestDbgCommand();return;}     /* dbg quest (DBG-QUEST-STAGES-69) */
    if(!Q_strcasecmp(a,"global")){global_readout();return;}        /* dbg mwscript global (DBG-GLOBAL-READOUT-73) */
    if(!Q_strcasecmp(a,"on") || !Q_strcasecmp(a,"true") || !Q_strcasecmp(a,"yes") || !strcmp(a,"1"))on=1;
    else if(!Q_strcasecmp(a,"off") || !Q_strcasecmp(a,"false") || !Q_strcasecmp(a,"no") || !strcmp(a,"0"))on=0;
    if(!Q_strcasecmp(a,"stats")){stats_readout();return;}
    if(!Q_strcasecmp(a,"result")){
        /* "aw_mwscript_status result TOPIC NPC [N]" (dbg mwscript result; MWSCRIPT-PLAYER-CONTROL-62's test aid): the
         * result script of NPC's answer on TOPIC runs as the dialogue window runs it, without the window: the answer
         * the NPC would give now, or its N-th answer on the topic (from 1, in the table's order) whatever its
         * conditions say. TOPIC and NPC in quotes when they hold spaces. */
        int nth=Cmd_Argc()>4?atoi(Cmd_Argv(4)):0;
        if(Cmd_Argc()<4 || Cmd_Argc()>5 || nth<0){
            Con_Printf("dbg mwscript result TOPIC NPC [N]: the result script of NPC's answer on TOPIC (N, its N-th answer)\n");
            return;
        }
        if(!load()){Con_Printf("dbg mwscript result: the scripts are not loaded\n");return;}
        AW_DebugUse(AW_DEBUG_USE_QUEST);   /* SAVE-ANCESTRY-75: the debug-use mark */
        AW_DialWindowRunResult(Cmd_Argv(2),Cmd_Argv(3),nth);
        return;
    }
    if(!Q_strcasecmp(a,"summon")){
        /* "aw_mwscript_status summon EFFECT SECONDS" (SUMMONED-CREATURES-62): a summoning effect lands on the player for
         * SECONDS, as a cast's Self effect does (a test and evidence route) */
        aw_actor_t *p;int effect=Cmd_Argc()>2?Q_atoi(Cmd_Argv(2)):0;float seconds=Cmd_Argc()>3?(float)Q_atoi(Cmd_Argv(3)):30;
        if(!AW_EffectSummon(effect) || !(seconds>0 && seconds<=3600) || !(p=player_record())){
            Con_Printf("Usage: aw_mwscript_status summon EFFECT SECONDS (EFFECT 102-116, 134; SECONDS 1-3600)\n");return;}
        AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
        Con_Printf("Summon: effect %d on you for %.0f s: %s (creature %s)\n",effect,seconds,
                   AW_EffectsLand(p,effect,AW_EFFECT_NO_ARG,1,seconds,AW_EFFECT_NO_SOURCE)?"landed":"refused",
                   summon_creature(effect)?summon_creature(effect):"none named");
        player_store(p);
        return;
    }
    if(!Q_strcasecmp(a,"call")){
        /* "aw_mwscript_status call FUNCTION [number] [faction]" (dbg mwscript call): one of the player's standing or
         * AddTopic calls through the same host route a script takes, on the player (a test and evidence route) */
        static struct {char *name;int fn;} calls[]={{"getpccrimelevel",AWF_GETPCCRIMELEVEL},
            {"setpccrimelevel",AWF_SETPCCRIMELEVEL},{"modpccrimelevel",AWF_MODPCCRIMELEVEL},
            {"modreputation",AWF_MODREPUTATION},{"getpcrank",AWF_GETPCRANK},{"pcraiserank",AWF_PCRAISERANK},
            {"pcjoinfaction",AWF_PCJOINFACTION},{"pcexpell",AWF_PCEXPELL},{"addtopic",AWF_ADDTOPIC},
            /* CONSOLE-QUEST-READS-64: the expulsion and faction reputation reads and their clears */
            {"pcexpelled",AWF_PCEXPELLED},{"getpcexpelled",AWF_PCEXPELLED},{"pcclearexpelled",AWF_PCCLEAREXPELLED},
            {"getpcfacrep",AWF_GETPCFACREP},{"setpcfacrep",AWF_SETPCFACREP},{"modpcfacrep",AWF_MODPCFACREP},
            {"pclowerrank",AWF_PCLOWERRANK}};
        aw_mwcell_t num[1],r;unsigned char str[2];int i,n=0,ns=0,fn=-1,done;char *f=Cmd_Argc()>2?Cmd_Argv(2):"";
        if(!Q_strcasecmp(f,"aifollow")){   /* the actor under the crosshair follows the player, as a script's AIFollow */
            edict_t *e=sv_player?AW_NPCTarget(sv_player,sv_player->v.v_angle):NULL;
            if(Cmd_Argc()>3){   /* or the actor of that record id ("aw_mwscript_status call aifollow indrele rathryon") */
                char id[64];int argi;id[0]=0;
                for(argi=3;argi<Cmd_Argc();argi++){if(argi>3)strncat(id," ",sizeof(id)-strlen(id)-1);strncat(id,Cmd_Argv(argi),sizeof(id)-strlen(id)-1);}
                e=NULL;
                for(argi=1;argi<sv.num_edicts && !e;argi++){
                    edict_t *x=EDICT_NUM(argi);eval_t *v;
                    if(!x->free && (v=field_source(x))!=NULL && v->string && !Q_strcasecmp(pr_strings+v->string,id))e=x;
                }
            }
            AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
            Con_Printf("dbg mwscript call aifollow: %s (%s)\n",
                       e && aw_mwscript_follow && aw_mwscript_follow(e,sv_player,0,NULL)?"following the player":"not possible",
                       e?pr_strings+e->v.netname:"no actor under the crosshair");
            return;
        }
        if(!Q_strcasecmp(f,"journal") || !Q_strcasecmp(f,"setjournalindex") || !Q_strcasecmp(f,"getjournalindex")){
            /* "call journal QUEST INDEX": a script's Journal (the dated entry, the notice; a lower index is ignored);
             * "call setjournalindex QUEST INDEX": SetJournalIndex (the index alone, no entry);
             * "call getjournalindex QUEST" (CONSOLE-QUEST-READS-64): GetJournalIndex, the index alone printed */
            int advance=!Q_strcasecmp(f,"journal");
            if(!Q_strcasecmp(f,"getjournalindex") && Cmd_Argc()>4){
                Con_Printf("dbg mwscript call getjournalindex QUEST: one argument\n");return;}
            int t,quests=load()?AW_MwvmTopicCount():0,found=-1;
            for(t=0;Cmd_Argc()>3 && t<quests && found<0;t++)if(topic_names && same_id(topic_names+topic_offsets[t],Cmd_Argv(3)))found=t;
            if(found<0){Con_Printf("dbg mwscript call journal QUEST [INDEX]: no such quest (the file must be loaded)\n");return;}
            if(Cmd_Argc()>4){AW_DebugUse(AW_DEBUG_USE_QUEST);host_journal_set(found,atoi(Cmd_Argv(4)),advance);AW_MwvmStateChanged();}   /* no INDEX: read it */
            Con_Printf("dbg mwscript call journal: %s %ld\n",topic_names+topic_offsets[found],(long)host_journal_get(found));
            return;
        }
        if(!Q_strcasecmp(f,"raiserank") || !Q_strcasecmp(f,"lowerrank")){
            /* the NPC under the crosshair, as a script's RaiseRank / LowerRank on it (DIALOGUE-COMPLETE-58) */
            edict_t *e=sv_player?AW_NPCTarget(sv_player,sv_player->v.v_angle):NULL;eval_t *v;aw_actor_t *npc=NULL;int row,now;
            if(e && AW_MwscriptActors() && (v=field_ref(e))!=NULL && v->_float>0 &&
               (row=row_of_edict(e))!=AW_ACTOR_NONE)npc=AW_ActorGet((uint32_t)v->_float,row,1);
            now=npc_rank_change(npc,!Q_strcasecmp(f,"raiserank"));
            /* SAVE-ANCESTRY-75: the debug-use mark */
            if(now>=0){AW_MwvmStateChanged();AW_DebugUse(AW_DEBUG_USE_QUEST);}
            Con_Printf("dbg mwscript call %s: %s, rank %s%d\n",f,e?pr_strings+e->v.netname:"no actor under the crosshair",
                       now>=0?"now ":"unchanged ",now>=0?now:AW_MwscriptNpcRank(e));
            return;
        }
        if(!Q_strcasecmp(f,"setdisposition") || !Q_strcasecmp(f,"moddisposition") || !Q_strcasecmp(f,"getdisposition")){
            /* the NPC under the crosshair, as a script's SetDisposition / ModDisposition N (CELL-CHANGES-59 slice 4) */
            edict_t *e=sv_player?AW_NPCTarget(sv_player,sv_player->v.v_angle):NULL;eval_t *v;aw_actor_t *npc=NULL;int row;
            if(Cmd_Argc()>4){   /* or the actor of that record id after N ("call setdisposition 70 fargoth") */
                char id[64];int argi;id[0]=0;
                for(argi=4;argi<Cmd_Argc();argi++){if(argi>4)strncat(id," ",sizeof(id)-strlen(id)-1);strncat(id,Cmd_Argv(argi),sizeof(id)-strlen(id)-1);}
                e=NULL;
                for(argi=1;argi<sv.num_edicts && !e;argi++){
                    edict_t *x=EDICT_NUM(argi);eval_t *s;
                    if(!x->free && (s=field_source(x))!=NULL && s->string && !Q_strcasecmp(pr_strings+s->string,id))e=x;
                }
            }
            if(e && AW_MwscriptActors() && (v=field_ref(e))!=NULL && v->_float>0 &&
               (row=row_of_edict(e))!=AW_ACTOR_NONE)npc=disposition_restore(AW_ActorGet((uint32_t)v->_float,row,1));
            if(npc && Cmd_Argc()>3 && Q_strcasecmp(f,"getdisposition")){
                if(!Q_strcasecmp(f,"setdisposition"))AW_ActorSetStat(npc,AWA_DISPOSITION,(float)atoi(Cmd_Argv(3)));
                else AW_ActorModStat(npc,AWA_DISPOSITION,(float)atoi(Cmd_Argv(3)));
                disposition_keep(npc);AW_MwvmStateChanged();
                AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
            }
            Con_Printf("dbg mwscript call %s: %s (ref %lu), disposition %d\n",f,e?pr_strings+e->v.netname:"no actor under the crosshair",
                       npc?(unsigned long)npc->reference:0ul,npc?(int)AW_ActorStat(npc,AWA_DISPOSITION):-1);
            return;
        }
        if(!Q_strcasecmp(f,"setglobal") || !Q_strcasecmp(f,"getglobal")){
            /* "call setglobal NAME VALUE" / "call getglobal NAME": a global by its id, as a script's Set / Get */
            int g,type=0,found=-1;
            if(load() && Cmd_Argc()>3){
                global_names_load();
                for(g=0;global_names && global_offsets && g<global_count && found<0;g++)
                    if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],Cmd_Argv(3)))found=g;
            }
            if(found<0){Con_Printf("dbg mwscript call %s NAME [VALUE]: no such global (the file must be loaded)\n",f);return;}
            AW_MwvmGlobalName(found,&type);
            if(!Q_strcasecmp(f,"setglobal") && Cmd_Argc()>4){
                aw_mwcell_t c;
                if(type==2)c.f=(float)Q_atof(Cmd_Argv(4));else c.i=atoi(Cmd_Argv(4));
                AW_MwvmGlobalSetBits(found,(uint32_t)c.i);
                AW_DebugUse(AW_DEBUG_USE_QUEST);   /* SAVE-ANCESTRY-75: the debug-use mark */
            }
            Con_Printf("dbg mwscript call %s: %s = %g (data start %s)\n",f,global_names+global_offsets[found],
                       type==2?(double)AW_MwvmGlobalFloat(found):(double)AW_MwvmGlobalInt(found),
                       AW_MwvmGlobalBits(found)==AW_MwvmGlobalStart(found)?"same":"changed");
            return;
        }
        if(!Q_strcasecmp(f,"setlocal") || !Q_strcasecmp(f,"getlocal")){
            /* CELL-CHANGES-59 slice 5: "call setlocal VALUE [REF]" sets local 0 of REF's script (no REF: the first object
             * attached to this map whose script has a local; remembered), "call getlocal [REF]" reads it, as a
             * script's "set REF.local to VALUE" */
            static uint32_t last_ref;uint32_t ref=0;int argi=!Q_strcasecmp(f,"setlocal")?4:3,script=-1,j;aw_mwcell_t v;
            char name[64];
            if(!load()){Con_Printf("dbg mwscript call %s: the scripts are not loaded\n",f);return;}
            if(Cmd_Argc()>argi)ref=(uint32_t)strtoul(Cmd_Argv(argi),NULL,10);
            else if(argi==3)ref=last_ref;
            for(j=0;!ref && j<AW_MwvmInstanceCount();j++){
                aw_mwvm_instance_t *in=AW_MwvmInstance(j);
                if(in && (in->flags&(AWI_USED|AWI_GLOBAL))==AWI_USED && in->reference && AW_MwvmLocalCount(in->script)>0)
                    ref=in->reference;
            }
            if(!ref || !AW_MwvmLocalGet(ref,0,&script,&v)){
                Con_Printf("dbg mwscript call %s: no script local on reference %lu\n",f,(unsigned long)ref);return;}
            last_ref=ref;
            if(argi==4 && Cmd_Argc()>3){AW_DebugUse(AW_DEBUG_USE_WORLD);AW_MwvmLocalSet(ref,script,0,(uint32_t)atoi(Cmd_Argv(3)));AW_MwvmLocalGet(ref,0,&script,&v);}
            read_string(AW_MwvmScriptName(script),name,sizeof(name));
            Con_Printf("dbg mwscript call %s: ref %lu script %s (row %d, %d locals), local 0 = %ld (%g)\n",f,
                       (unsigned long)ref,name,script,AW_MwvmLocalCount(script),(long)v.i,(double)v.f);
            return;
        }
        if(!Q_strcasecmp(f,"startscript") || !Q_strcasecmp(f,"stopscript") || !Q_strcasecmp(f,"scriptrunning") ||
           !Q_strcasecmp(f,"globallocal")){
            /* "call startscript ROW" / "stopscript ROW" / "scriptrunning ROW", as a script's StartScript / StopScript /
             * ScriptRunning on the script of that row; "call globallocal ROW [VALUE]": its local 0 */
            int s=Cmd_Argc()>3?atoi(Cmd_Argv(3)):-1;char name[64];
            if(!load() || s<0 || s>=AW_MwvmScriptCount()){Con_Printf("dbg mwscript call %s ROW: no such script row\n",f);return;}
            if(!Q_strcasecmp(f,"startscript") || !Q_strcasecmp(f,"stopscript")){
                AW_DebugUse(AW_DEBUG_USE_WORLD);AW_MwvmGlobalScriptSet(s,!Q_strcasecmp(f,"startscript"));AW_MwvmStateChanged();}
            if(!Q_strcasecmp(f,"globallocal") && Cmd_Argc()>4){
                AW_DebugUse(AW_DEBUG_USE_WORLD);AW_MwvmGlobalScriptLocal(s,0,(uint32_t)atoi(Cmd_Argv(4)));}
            read_string(AW_MwvmScriptName(s),name,sizeof(name));
            {int j,local=0;
             for(j=0;j<AW_MwvmInstanceCount();j++){aw_mwvm_instance_t *in=AW_MwvmInstance(j);
                 if(in && (in->flags&AWI_GLOBAL) && !in->reference && in->script==s && AW_MwvmLocalCount(s)>0)local=(int)AW_MwvmLocal(j,0).i;}
             Con_Printf("dbg mwscript call %s: %s (row %d, %d locals, start script %s): %s, local 0 = %d\n",f,name,s,
                        AW_MwvmLocalCount(s),AW_MwvmStartsAtLoad(s)?"yes":"no",AW_MwvmScriptRunning(s)?"running":"not running",local);}
            return;
        }
        if(!Q_strcasecmp(f,"placeatpc")){
            /* MWSCRIPT-PLACE-OBJECTS-62: "call placeatpc ID [COUNT DISTANCE DIRECTION]" (ID: the record id of a PLAC row,
             * in quotes when it has a space), as a script's PlaceAtPC through the same host route */
            uint32_t off,rows,bytes,row;char id[64];aw_mwcell_t c[4];int found=-1;
            if(!load() || Cmd_Argc()<4 || !AW_MwvmSection("PLAC",&off,&rows,&bytes)){
                Con_Printf("dbg mwscript call placeatpc ID [COUNT DISTANCE DIRECTION]: the file must be loaded\n");return;}
            for(row=0;row<rows && found<0;row++){
                if(resident && off+12*row+12<=resident_bytes){
                    const unsigned char *p=resident+off+12*row;
                    if(read_string((p[0]<<8)|p[1],id,sizeof(id)) && same_id(id,Cmd_Argv(3)))found=(int)row;
                }
            }
            if(found<0){Con_Printf("dbg mwscript call placeatpc: %s is not named by any Place call of the game\n",Cmd_Argv(3));return;}
            c[0].i=Cmd_Argc()>4?atoi(Cmd_Argv(4)):1;c[1].f=Cmd_Argc()>5?(float)Q_atof(Cmd_Argv(5)):128.0f;
            c[2].i=Cmd_Argc()>6?atoi(Cmd_Argv(6)):0;c[3].i=found;
            {unsigned long before=places,spawned=placed_spawned;
             AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
             place_call(-1,AW_MWVM_PLAYER,AWF_PLACEATPC,c,4);
             Con_Printf("dbg mwscript call placeatpc: %s (row %d): %lu made, %lu actors spawned (%s)\n",Cmd_Argv(3),found,
                        places-before,placed_spawned-spawned,places>before?"placed":"not possible: see aw_mwscript_status");}
            return;
        }
        {   /* "call disableplayercontrols" / "call enableplayermagic" / "call getplayerjumpingdisabled" ... (the control
             * switches, MWSCRIPT-PLAYER-CONTROL-62): by the same host route a script's call takes */
            static const short fns[3][9]={
                {AWF_DISABLEPLAYERCONTROLS,AWF_DISABLEPLAYERFIGHTING,AWF_DISABLEPLAYERJUMPING,AWF_DISABLEPLAYERLOOKING,
                 AWF_DISABLEPLAYERMAGIC,AWF_DISABLEPLAYERVIEWSWITCH,AWF_DISABLEVANITYMODE,AWF_DISABLETELEPORTING,
                 AWF_DISABLELEVITATION},
                {AWF_ENABLEPLAYERCONTROLS,AWF_ENABLEPLAYERFIGHTING,AWF_ENABLEPLAYERJUMPING,AWF_ENABLEPLAYERLOOKING,
                 AWF_ENABLEPLAYERMAGIC,AWF_ENABLEPLAYERVIEWSWITCH,AWF_ENABLEVANITYMODE,AWF_ENABLETELEPORTING,
                 AWF_ENABLELEVITATION},
                {AWF_GETPLAYERCONTROLSDISABLED,AWF_GETPLAYERFIGHTINGDISABLED,AWF_GETPLAYERJUMPINGDISABLED,
                 AWF_GETPLAYERLOOKINGDISABLED,AWF_GETPLAYERMAGICDISABLED,AWF_GETPLAYERVIEWSWITCHDISABLED,
                 AWF_GETVANITYMODEDISABLED,-1,-1}};
            static const char *const pre[3]={"disable","enable","get"};
            int v,b;char name[48];
            for(v=0;v<3;v++)for(b=0;b<9;b++){
                if(fns[v][b]<0)continue;
                Q_snprintf(name,sizeof(name),"%s%s%s",pre[v],AW_ControlName(1<<b),v==2?"disabled":"");
                if(Q_strcasecmp(f,name))continue;
                /* SAVE-ANCESTRY-75: the debug-use mark: a switch set, not read */
                if(v<2)AW_DebugUse(AW_DEBUG_USE_WORLD);
                r.i=0;done=host_call(-1,AW_MWVM_PLAYER,fns[v][b],NULL,0,NULL,0,&r);
                Con_Printf("dbg mwscript call %s: %s%s; switches off now: mask %d\n",name,done?"done":"not kept",
                           v==2?(r.i?", reads 1 (off)":", reads 0 (on)"):"",AW_ControlsDisabled());
                return;
            }
        }
        if(!Q_strcasecmp(f,"forcegreeting")){   /* the actor under the crosshair greets, as a script's ForceGreeting */
            edict_t *e=sv_player?AW_NPCTarget(sv_player,sv_player->v.v_angle):NULL;
            AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
            Con_Printf("dbg mwscript call forcegreeting: %s (%s)\n",script_greeting(e)?"greeting played":"not possible",
                       e?pr_strings+e->v.netname:"no actor under the crosshair");
            return;
        }
        for(i=0;i<(int)(sizeof(calls)/sizeof(calls[0]));i++)if(!Q_strcasecmp(f,calls[i].name))fn=calls[i].fn;
        if(fn<0 || !load()){Con_Printf("dbg mwscript call: getpccrimelevel, setpccrimelevel N, modpccrimelevel N, "
                                       "modreputation N, getpcrank FACTION, pcraiserank FACTION, pcjoinfaction FACTION, "
                                       "pcexpell FACTION, pcexpelled FACTION, pcclearexpelled FACTION, getpcfacrep FACTION, "
                                       "setpcfacrep N FACTION, modpcfacrep N FACTION, pclowerrank FACTION, addtopic ROW, "
                                       "journal QUEST INDEX, setjournalindex QUEST INDEX, getjournalindex QUEST "
                                       "(the file must be loaded)\n");return;}
        for(i=3;i<Cmd_Argc();i++){
            char *s=Cmd_Argv(i);
            if((s[0]>='0' && s[0]<='9') || s[0]=='-'){
                num[0].i=atoi(s);if(fn==AWF_SETPCCRIMELEVEL || fn==AWF_MODPCCRIMELEVEL)num[0].f=(float)Q_atof(s);n=1;}
            else{   /* a faction: its string index is not known here, so the call goes by name below */
                int at=find_string(s);
                if(at>=0){str[0]=(unsigned char)(at>>8);str[1]=(unsigned char)at;ns=1;}
                else{Con_Printf("dbg mwscript call: no string %s in the file\n",s);return;}
            }
        }
        if(fn!=AWF_GETPCCRIMELEVEL && fn!=AWF_GETPCRANK && fn!=AWF_PCEXPELLED && fn!=AWF_GETPCFACREP)
            /* SAVE-ANCESTRY-75: the debug-use mark: the standing, the factions, the topics set */
            AW_DebugUse(AW_DEBUG_USE_QUEST);
        r.i=0;done=host_call(-1,AW_MWVM_PLAYER,fn,num,n,str,ns,&r);
        Con_Printf("dbg mwscript call %s: %s, answer %d (%.1f); crime level %d, reputation %d, topics known %d\n",f,
                   done?"carried out":"not carried out",(int)r.i,r.f,AW_StandingCrime(),AW_StandingReputation(),topics_known());
        return;
    }
    if(on<0 && Q_strcasecmp(a,"about")){status_counts();return;}
    if(on>=0)Cvar_SetValue(mwscript.name,(float)on);
    if(on==0)AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark: the game's scripts stopped */
    if(!mwscript.value)   /* off: the scripts' sounds stop with it (the tick no longer runs them) */
        for(k=0;k<LOOPS;k++)if(loops[k].used)loop_stop(k);
    Con_Printf("MWScript %s (aw_mwscript %d, default 1, saved): %s\n",mwscript.value?"ON":"OFF",(int)mwscript.value,
               mwscript.value?"the game's compiled scripts run: ambient and activator sounds, NPC voice lines, music "
               "cues, journal and globals, object state (Disable, Lock), actor records and AIWander (with the Wander "
               "packages, chim actors ambient). Functions not carried out yet are counted and logged once.":
               "no compiled script runs; the scripts' sounds stopped. dbg mwscript on runs them again.");
    if(mwscript.value)load();
    if(resident)Con_Printf("file id1/%s: format AWMS %d, %lu bytes on disk, %d scripts, %lu bytes kept (one block, "
                           "outside the Quake heap); bindings read per map\n",FILE_NAME,(resident[4]<<8)|resident[5],
                           file_bytes,AW_MwvmScriptCount(),resident_bytes);
    else Con_Printf("file id1/%s: not loaded (%s)\n",FILE_NAME,load_why);
    status_counts();
}
/* The actor block of a saved game (feature 16), with the player's standing and known topics after it (v0.0.57,
 * MWSCRIPT-STANDING-NOT-SAVED-57): [actor records][AWPS standing]["AWKT" u16 rows u16 bytes, the known-topic bits]
 * [u32 bytes of the two]["AWTR"]. A save of an earlier version has no trailer: its block is the actor records. */
/* CELL-CHANGES-59 slice 4: the scripts' globals (only those that differ from the data), every quest's stage and the
 * topics the player knows, written into the world change list's tables before a save and read back after a load
 * (OpenMW 0.51 globals.cpp, journalimp.cpp, dialoguemanagerimp.cpp: kept by record id; our own code). Topics by
 * the name hash of their TOPC row, read from disk on demand (no resident copy), so a rebuilt topic table in another
 * order keeps them. */
static unsigned long script_refused;
static int fact_get(const char *id,int32_t *out){return AW_LedgerFact(&aw_ledger,id,out);}
static int fact_set(const char *id,int32_t value){return AW_LedgerFactSet(&aw_ledger,id,value);}
static uint32_t topic_key(unsigned long h){uint32_t k=(uint32_t)(h&0xFFFFFFFFul);return k?k:1u;}
/* the rows' name hashes, read from disk once per loaded file and kept (4 bytes a row: 2,098 rows = 8.4 KB), so a save
 * or a load does not read the file again (the emulator's disk stall, CHIM-SEYDA-BALMORA-LOAD-HANG-43) */
static uint32_t *topic_hash_cache;static int topic_hash_rows;
static const uint32_t *topic_hash_table(void){
    unsigned long *h;int i;
    if(!known_topics || topic_rows<=0)return NULL;
    if(topic_hash_cache && topic_hash_rows==topic_rows)return topic_hash_cache;
    free(topic_hash_cache);topic_hash_cache=NULL;topic_hash_rows=0;
    if(!(h=(unsigned long *)AW_TryMalloc(sizeof(unsigned long)*(size_t)topic_rows)))return NULL;
    if(AW_MwscriptTopicHashes(h,topic_rows)==topic_rows &&
       (topic_hash_cache=(uint32_t *)AW_TryMalloc(sizeof(uint32_t)*(size_t)topic_rows))!=NULL){
        for(i=0;i<topic_rows;i++)topic_hash_cache[i]=topic_key(h[i]);
        topic_hash_rows=topic_rows;
    }
    free(h);
    return topic_hash_cache;
}
/* CELL-CHANGES-59 slice 5: the scripts' locals and the running global scripts on the list (OpenMW 0.51 livecellref.cpp,
 * locals.cpp, globalscripts.cpp: a reference's locals are part of its saved state; a global script is saved with its
 * running state and locals; our own code). Scripts by the name hash of their id, with their row as a hint: the name of
 * a row is read from disk once per session and kept (SCRIPT_NAMES rows at most, 8 bytes each), so a save or a load reads
 * only the names of the scripts it has not met yet. */
#define SCRIPT_NAMES 2048
AW_RESIDENT_GROWS("script name hashes met (CELL-CHANGES-59)",SCRIPT_NAMES,8);
typedef struct {uint32_t hash;uint16_t script;} script_name_t;
static script_name_t *script_names;static int script_name_count,script_name_capacity;
static FILE *script_names_file;static long script_names_base;
/* the compiled file, open while a save or a load handles the scripts' values (script_names_done closes it) */
static int names_file(void){
    if(script_names_file)return 1;
    if(COM_FOpenFile(FILE_NAME,&script_names_file)<=0 || !script_names_file){
        if(script_names_file)fclose(script_names_file);
        script_names_file=NULL;return 0;}
    script_names_base=ftell(script_names_file);
    return 1;
}
static uint32_t script_hash(int script){
    int lo=0,hi=script_name_count,n;char name[64];uint32_t h;
    if(script<0 || script>=AW_MwvmScriptCount())return 0;
    while(lo<hi){int mid=(lo+hi)/2;if((int)script_names[mid].script<script)lo=mid+1;else hi=mid;}
    if(lo<script_name_count && (int)script_names[lo].script==script)return script_names[lo].hash;
    if(!names_file())return 0;
    n=read_string_from(script_names_file,script_names_base,AW_MwvmScriptName(script),name,sizeof(name));
    if(n<=0)return 0;
    h=AW_LedgerNameHash(name);
    if(script_name_count==script_name_capacity && script_name_capacity<SCRIPT_NAMES){
        int want=script_name_capacity?script_name_capacity*2:64;script_name_t *grown;
        if(want>SCRIPT_NAMES)want=SCRIPT_NAMES;
        if((grown=(script_name_t *)AW_TryRealloc(script_names,(unsigned long)want*sizeof(script_name_t)))!=NULL){
            script_names=grown;script_name_capacity=want;}
    }
    if(script_name_count<script_name_capacity){
        memmove(&script_names[lo+1],&script_names[lo],(size_t)(script_name_count-lo)*sizeof(script_name_t));
        script_names[lo].hash=h;script_names[lo].script=(uint16_t)script;script_name_count++;
    }
    return h;
}
/* SAVE-SCRIPT-ROW-HINT-ONLY-65, SAVE-ITEM-SCRIPT-LOCALS-66 (v0.0.66): the compiled file's tables a save and a load
 * need (tools/mwscript/awms.py), each read whole in one read while the scripts' values are handled and given back
 * after it (script_names_done), never kept for play:
 *   LOCN  each script's variables by name (8 bytes a script with variables: u16 script, u8 variables, u8 flags, u32
 *         its first key; then a u32 key per variable): a local is saved with its variable's key and its script with
 *         its layout signature, and restored by name when the script's variables changed (aw_ledger.h slice 8);
 *   HITM  the items placed holders hold (u32 held key, u32 the name hash of the item's id): a held item's values are
 *         kept by (holder, item), not by its ordinal among the holder's items;
 *   SCRH  every script row's name hash (u32 a row): a script whose row moved in a rebuilt file is found with one read,
 *         not a name read per row (8,618 rows with the dialogue's result scripts; SCRIPT_NAMES keeps 2,048).
 * The game with both expansions: LOCN 16 KB (811 scripts, 2,430 variables), HITM 4 KB (491 rows), SCRH 34 KB.
 * Without one (an older file): locals by their slot as before; a held item's values cannot be named (refused). */
typedef struct {unsigned char *data;uint32_t rows,bytes;int state;} save_table_t;   /* 1 read, -1 none, -2 unreadable */
static save_table_t save_locn,save_hitm,save_scrh;
static int save_table(save_table_t *t,const char *tag,uint32_t row_bytes){
    uint32_t off,rows,bytes;
    if(t->state)return t->state;
    if(!AW_MwvmSection(tag,&off,&rows,&bytes) || !rows){t->state=-1;return -1;}
    if(bytes<row_bytes*rows || !names_file() || !(t->data=(unsigned char *)AW_TryMalloc((unsigned long)bytes)) ||
       fseek(script_names_file,script_names_base+(long)off,SEEK_SET) || fread(t->data,1,bytes,script_names_file)!=bytes){
        free(t->data);t->data=NULL;t->state=-2;return -2;}
    t->rows=rows;t->bytes=bytes;t->state=1;
    return 1;
}
static void save_tables_done(void){
    free(save_locn.data);free(save_hitm.data);free(save_scrh.data);
    memset(&save_locn,0,sizeof(save_locn));memset(&save_hitm,0,sizeof(save_hitm));memset(&save_scrh,0,sizeof(save_scrh));
}
static void script_names_done(void){if(script_names_file){fclose(script_names_file);script_names_file=NULL;}save_tables_done();}
static uint32_t be32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
/* script row S's variable keys from LOCN (*COUNT of them), NULL when the file names none of its variables (no LOCN,
 * no row, or a row that does not match the script: then by the slot). Off the Amiga task stack. */
static uint32_t locn_now[256];static int locn_now_script=-1;
static const uint32_t *locn_keys(int s,int *count){
    int lo=0,hi,i,n;const unsigned char *r;uint32_t at,first;
    *count=0;
    if(save_table(&save_locn,"LOCN",8)!=1)return NULL;
    if(locn_now_script==s){*count=AW_MwvmLocalCount(s);return locn_now;}
    hi=(int)save_locn.rows;at=8u*save_locn.rows;
    while(lo<hi){int mid=(lo+hi)/2;r=save_locn.data+8*mid;if(((r[0]<<8)|r[1])<s)lo=mid+1;else hi=mid;}
    if(lo>=(int)save_locn.rows)return NULL;
    r=save_locn.data+8*lo;
    if(((r[0]<<8)|r[1])!=s)return NULL;
    n=r[2];first=be32(r+4);
    if(!n || n!=AW_MwvmLocalCount(s) || at+4u*(first+(uint32_t)n)>save_locn.bytes)return NULL;
    for(i=0;i<n;i++)locn_now[i]=be32(save_locn.data+at+4u*(first+(uint32_t)i));
    locn_now_script=s;*count=n;
    return locn_now;
}
/* MWSCRIPT-ONPCHITME-NEVER-SET-68: the player's blow at an NPC or creature (a hit or a miss in reach, or a harmful
 * spell) sets the variable OnPCHitMe of that actor's own script to 1; the script sets it back itself (OpenMW 0.51
 * mwclass/npc.cpp and creature.cpp onHit: setVarByInt(script, "onpchitme", 1)). 32 scripts of the three masters
 * declare it (19 of them Solstheim's) and 31 test it; nothing set it, so they waited for a blow for ever.
 * The variable's slot is found by its name's key among the script's LOCN keys (the save's table of variable names, on
 * disk: one read of that table for the first blow at an actor of a script, then kept here per script row; an older
 * file without LOCN: never set, counted). An actor without a script instance costs one walk of the instances. */
extern void (*aw_combat_pc_hit)(struct edict_s *victim);   /* aw_combat.c; not in aw_combat.h (the CHIM world's key) */
#define PCHIT_MEMO 16
static struct {int script,slot;} pchit_memo[PCHIT_MEMO];static int pchit_next;   /* the counts: with the status' own */
static int pchit_slot(int script){
    int i,n=0,slot=-1;const uint32_t *keys;uint32_t want=AW_LedgerNameHash("onpchitme")&0x3FFFFFFFu;
    for(i=0;i<pchit_count;i++)if(pchit_memo[i].script==script)return pchit_memo[i].slot;
    keys=locn_keys(script,&n);
    if(!keys)pchit_unnamed++;
    for(i=0;keys && i<n;i++)if((keys[i]&0x3FFFFFFFu)==want){slot=i;break;}   /* bits 30-31: the variable's type */
    script_names_done();locn_now_script=-1;
    i=pchit_count<PCHIT_MEMO?pchit_count++:(pchit_next=(pchit_next+1)%PCHIT_MEMO);
    pchit_memo[i].script=script;pchit_memo[i].slot=slot;
    return slot;
}
static void pc_hit(edict_t *e){
    uint32_t ref=ref_of_edict(e);int i,slot,script=-1;
    pchit_blows++;
    if(!ref || !AW_MwvmLoaded())return;
    for(i=0;i<AW_MwvmInstanceCount();i++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(i);
        if(in && (in->flags&(AWI_USED|AWI_GLOBAL))==AWI_USED && in->reference==ref){script=in->script;break;}
    }
    if(script<0 || (slot=pchit_slot(script))<0)return;
    if(AW_MwvmLocalSet(ref,script,slot,1)){pchit_set++;AW_MwvmStateChanged();}
}
/* quakedef.h aw_ambient_script_local: a follower's script local by its name's key among the script's LOCN keys (as
 * OnPCHitMe above), its value as the instance holds it (attached, else parked); nothing set, no script run. The table
 * is read for the call and let go (a door crossing, a few followers). */
static int ambient_script_local(edict_t *e,const char *name,long *value){
    uint32_t ref=ref_of_edict(e),want;int script=-1,n=0,i,slot=-1,is_float=0;const uint32_t *keys;aw_mwcell_t cell;
    *value=0;
    if(!ref || !AW_MwvmLoaded() || !AW_MwvmLocalGet(ref,0,&script,&cell) || script<0)return 0;   /* no locals */
    want=AW_LedgerNameHash(name)&0x3FFFFFFFu;
    keys=locn_keys(script,&n);
    for(i=0;keys && i<n;i++)if((keys[i]&0x3FFFFFFFu)==want){slot=i;is_float=(keys[i]>>30)==AW_LEDGER_LOCAL_FLOAT;break;}
    script_names_done();locn_now_script=-1;
    if(!keys)return -1;
    if(slot<0 || !AW_MwvmLocalGet(ref,slot,&script,&cell))return 0;
    *value=is_float?(long)cell.f:(long)cell.i;
    return 1;
}
/* --- DBG-REST-73: the sleep scripts' outcome of a dbg rest or dbg wait (aw_wait.c aw_rest_debug_scripts), read, never
 * changed. At the start the WakeUpPC and placement counts are taken and the Random of Tribunal's dbAttackScript (the
 * Dark Brotherhood's attack while the player sleeps) is watched (aw_mwvm.c AW_MwvmWatchRandom: counted, not changed);
 * one frame after the end the counts again and the script's own variables by name (LOCN, as OnPCHitMe above): its roll
 * (dbchance, "set dbchance to Random 100"), its chance (othermod: 90, 70, 50, 40 or 20 by the player's level band
 * playerLevel 5..1, less attackmod, 10 for each earlier attack, attackonce), so the log says whether the assassin came or
 * would have come: Tribunal's script attacks on a roll at or under the chance, once per sleep, never at TR_dbAttack 50 or
 * more nor in the Census and Excise Office (the script's text, Tribunal.esm SCPT dbattackScript). --- */
void AW_MwvmWatchRandom(int script);              /* aw_mwvm.c */
unsigned long AW_MwvmWatchedRandom(float *last);
extern void (*aw_rest_debug_scripts)(int phase);   /* aw_wait.c */
static struct {int script,count;unsigned long wakes,places;} sleep_watch={-2,-1,0,0};
static int sleep_script(void){   /* dbAttackScript's row, found once per loaded file (one name read to check it) */
    char name[64];int n=AW_MwvmScriptCount();
    if(!mwscript.value || !resident || !n)return -1;
    if(sleep_watch.count==n && (sleep_watch.script<0 ||
       (read_string(AW_MwvmScriptName(sleep_watch.script),name,sizeof(name)) && !Q_strcasecmp(name,"dbattackscript"))))
        return sleep_watch.script;
    sleep_watch.count=n;sleep_watch.script=script_named("dbattackscript");
    return sleep_watch.script;
}
/* a global script's variable NAME now: 1 found, *VALUE as a number (a float's or a whole one's) */
static int sleep_local(int script,const char *name,float *value){
    int i,n=0,slot=-1,k;const uint32_t *keys;uint32_t want=AW_LedgerNameHash(name)&0x3FFFFFFFu,type=0;
    keys=locn_keys(script,&n);
    for(i=0;keys && i<n;i++)if((keys[i]&0x3FFFFFFFu)==want){slot=i;type=keys[i]>>30;break;}
    script_names_done();locn_now_script=-1;
    if(slot<0)return 0;
    for(k=0;k<AW_MwvmInstanceCount();k++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(k);aw_mwcell_t c;
        if(!in || !(in->flags&AWI_USED) || !(in->flags&AWI_GLOBAL) || (int)in->script!=script)continue;
        c=AW_MwvmLocal(k,slot);*value=type==2?c.f:(float)c.i;
        return 1;
    }
    return 0;
}
static void sleep_report(int phase){   /* 0 the rest starts, 1 its report, 2 it ended without one (the game left) */
    int s;
    if(phase==2){AW_MwvmWatchRandom(-1);return;}
    s=sleep_script();
    if(phase==0){
        sleep_watch.wakes=wakeups;sleep_watch.places=places;
        AW_MwvmWatchRandom(s);
        return;
    }
    {float last=-1,roll=0,chance=0,mod=0,band=0;unsigned long draws=AW_MwvmWatchedRandom(&last);
     static const int base[6]={0,20,40,50,70,90};
     AW_MwvmWatchRandom(-1);
     Con_Printf("sleep scripts: WakeUpPC %lu, placements %lu during the hours\n",wakeups-sleep_watch.wakes,
                places-sleep_watch.places);
     if(s<0){Con_Printf("sleep scripts: dbAttackScript is not in this build (Tribunal is not among its masters, or the "
                        "scripts are off)\n");return;}
     if(!AW_MwvmScriptRunning(s)){Con_Printf("sleep scripts: dbAttackScript is not running (Tribunal's start, "
                                             "MarkTRStartScript, starts it): no attack can come\n");return;}
     if(!draws){Con_Printf("sleep scripts: dbAttackScript did not roll: it rolls once per sleep, only while the player "
                           "sleeps (not in a wait), never at TR_dbAttack 50 or more nor in the Census and Excise Office\n");
                return;}
     if(!sleep_local(s,"dbchance",&roll) || !sleep_local(s,"othermod",&chance))roll=last,chance=-1;
     sleep_local(s,"attackmod",&mod);sleep_local(s,"playerlevel",&band);
     if(chance<0){Con_Printf("sleep scripts: dbAttackScript rolled %.0f (%lu draw%s); its chance is not readable in this "
                             "build (no variable names)\n",last,draws,draws==1?"":"s");return;}
     Con_Printf("sleep scripts: dbAttackScript rolled %.0f of 0..99 (%lu draw%s), chance %.0f (%d for level band %.0f, less "
                "%.0f for earlier attacks): %s\n",roll,draws,draws==1?"":"s",chance,band>=1 && band<=5?base[(int)band]:0,band,
                mod,roll<=chance?"at or under it: the assassin comes":"over it: no assassin this sleep");
    }
}
/* MWSCRIPT-FORCEGREETING-TALK-RULES-68: a script's ForceGreeting on actor E. The original opens the conversation for
 * any enabled actor, whatever the use key would do (OpenMW 0.51 mwscript/dialogueextensions.cpp OpForceGreeting:
 * pushGuiMode(GM_Dialogue, ptr); mwdialogue/dialoguemanagerimp.cpp startDialogue refuses a dead actor), and holds it
 * back while the player is a werewolf unless the actor's own script declares the variable AllowWerewolfForceGreeting.
 * Before, only an actor the talk rule allows was greeted, so a person in a fight (Toralf of Raven Rock after the blow),
 * knocked down, or asked in the frame its fight ended, opened nothing, and a werewolf player was greeted by anyone.
 * Now: the talk's own greeting when the rule allows; else, for a living person with a row in the dialogue table, the
 * window opens directly with the greeting picked from the table (as the arrest does, crime_greet). The world stands
 * still while the window is open (key_dest), so a fight waits and goes on after it unless the script or the
 * conversation ended it. Still refused, each counted: a dead actor, an opening-scene role (it talks by its own
 * story), an actor without a row in the dialogue table (every creature: the table holds people only,
 * DIALOGUE-CREATURE-SPEAKERS-66), an open window.
 * Cost: flags; for a werewolf player one walk of the script instances and, once per script, the names table (8 kept). */
#define WEREGREET_MEMO 8
static struct {int script,allowed;} weregreet_memo[WEREGREET_MEMO];static int weregreet_count,weregreet_next;
static int werewolf_greeting(uint32_t ref){
    int i,n=0,script=-1,allowed=0;const uint32_t *keys;
    uint32_t want=AW_LedgerNameHash("allowwerewolfforcegreeting")&0x3FFFFFFFu;
    if(!ref || !AW_MwvmLoaded())return 0;
    for(i=0;i<AW_MwvmInstanceCount();i++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(i);
        if(in && (in->flags&(AWI_USED|AWI_GLOBAL))==AWI_USED && in->reference==ref){script=in->script;break;}
    }
    if(script<0)return 0;
    for(i=0;i<weregreet_count;i++)if(weregreet_memo[i].script==script)return weregreet_memo[i].allowed;
    keys=locn_keys(script,&n);
    for(i=0;keys && i<n;i++)if((keys[i]&0x3FFFFFFFu)==want){allowed=1;break;}   /* bits 30-31: the variable's type */
    script_names_done();locn_now_script=-1;
    i=weregreet_count<WEREGREET_MEMO?weregreet_count++:(weregreet_next=(weregreet_next+1)%WEREGREET_MEMO);
    weregreet_memo[i].script=script;weregreet_memo[i].allowed=allowed;
    return allowed;
}
static int script_greeting(edict_t *e){
    aw_talk_facts_t f;
    if(!e || e->free || e==sv_player || !sv_player || !is_actor(e)){greetings_missed++;return 0;}
    if(aw_move_werewolf && !werewolf_greeting(ref_of_edict(e))){greetings_werewolf++;greetings_missed++;return 0;}
    if(talk_greeting(e)){greetings++;return 1;}
    if(!AW_TalkFacts(e,&f) || f.dead || AW_DialWindowActive() ||
       (!f.actor && !strcmp(pr_strings+e->v.classname,"aw_npc"))){greetings_missed++;return 0;}
    if(AW_GlutNpcOf(e)<0){greetings_norow++;greetings_missed++;return 0;}
    if(!AW_DialWindowOpen(e,"",0)){greetings_missed++;return 0;}
    greetings_forced++;greetings++;return 1;
}
/* DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70): Companion Share, the original's rules as OpenMW 0.53 keeps them (our
 * own code): a person or creature whose script declares the local "companion" and holds it not 0 offers the entry in
 * the talk window (mwgui/dialogue.cpp 883-895, aw_dial_links.c AW_DialCompanionOffer); its share window lists its own
 * things (aw_actorstate.c AW_ActorShareItems: its record, the store its scripts use) and the player's, a thing moves
 * either way without a crime, and while its script declares "minimumprofit" every thing put in adds its value x the
 * count and every thing taken out takes it off (companionitemmodel.cpp 8-58), the script reading it (Calvus Horatius'
 * Mercenary_Calvus quits when it is below 0). In the three masters three scripts declare companion: Mercenary_Calvus
 * (Tribunal; a float minimumProfit), packrat (Tribunal's pack rat) and beastbearScript (Bloodmoon's Good Beast).
 * The variables are found by their name's key among the script's LOCN keys (as OnPCHitMe, pc_hit above): one read of
 * that table per script, then kept here (8 scripts). Cost: a walk of nothing per frame; per talk one local read. */
#define SHARE_COMPANION 0
#define SHARE_PROFIT 1
#define SHARE_MEMO 8
static struct {int script;int slot[2],type[2];} share_memo[SHARE_MEMO];static int share_memo_count,share_memo_next;
static void share_slots(int script,int *slot,int *type){
    static const char *const names[2]={"companion","minimumprofit"};
    int i,k,n=0;const uint32_t *keys;uint32_t want[2];
    for(i=0;i<share_memo_count;i++)if(share_memo[i].script==script){
        for(k=0;k<2;k++){slot[k]=share_memo[i].slot[k];type[k]=share_memo[i].type[k];}
        return;}
    for(k=0;k<2;k++){want[k]=AW_LedgerNameHash(names[k])&0x3FFFFFFFu;slot[k]=-1;type[k]=0;}
    keys=locn_keys(script,&n);
    for(i=0;keys && i<n;i++)for(k=0;k<2;k++)
        if(slot[k]<0 && (keys[i]&0x3FFFFFFFu)==want[k]){slot[k]=i;type[k]=(int)(keys[i]>>30);}   /* 0 short 1 long 2 float */
    script_names_done();locn_now_script=-1;
    i=share_memo_count<SHARE_MEMO?share_memo_count++:(share_memo_next=(share_memo_next+1)%SHARE_MEMO);
    share_memo[i].script=script;
    for(k=0;k<2;k++){share_memo[i].slot[k]=slot[k];share_memo[i].type[k]=type[k];}
}
/* REFERENCE's variable WHICH: 1 when its script declares it, *VALUE its whole number (a float cut, as getIntVar) */
static int share_local(uint32_t ref,int which,int *value){
    int script,s,slot[2],type[2];aw_mwcell_t v;
    *value=0;
    if(!ref || !AW_MwvmLoaded() || !AW_MwvmLocalGet(ref,0,&script,&v))return 0;   /* attached, else parked */
    share_slots(script,slot,type);
    if(slot[which]<0 || !AW_MwvmLocalGet(ref,slot[which],&s,&v))return 0;
    *value=type[which]==2?(int)v.f:(int)v.i;
    return 1;
}
/* the same set to VALUE (setVarByInt: a float takes the number, a short or long the whole number) */
static int share_local_set(uint32_t ref,int which,int value){
    int script,slot[2],type[2];aw_mwcell_t v;
    if(!ref || !AW_MwvmLoaded() || !AW_MwvmLocalGet(ref,0,&script,&v))return 0;
    share_slots(script,slot,type);
    if(slot[which]<0)return 0;
    if(type[which]==2)v.f=(float)value;else v.i=(int32_t)value;
    if(!AW_MwvmLocalSet(ref,script,slot[which],(uint32_t)v.i))return 0;
    AW_MwvmStateChanged();
    return 1;
}
int AW_MwscriptCompanionLocal(edict_t *e,long *value){
    int v=0,declared=e && !e->free && share_local(ref_of_edict(e),SHARE_COMPANION,&v);
    if(value)*value=v;
    return declared;
}
/* the loaded actor of REFERENCE (its edict by the map's reference table, else by a walk: a follower that came along) */
static edict_t *share_edict(uint32_t ref){
    edict_t *e=edict_of(entity_of_reference(ref));int i;
    if(e && !e->free && ref_of_edict(e)==ref)return e;
    for(i=1;ref && i<sv.num_edicts;i++){e=EDICT_NUM(i);if(!e->free && ref_of_edict(e)==ref)return e;}
    return NULL;
}
static aw_actor_t *share_record(uint32_t ref){edict_t *e=share_edict(ref);return e?record_of_edict(e):NULL;}
static int share_here(unsigned reference){
    edict_t *e=share_edict(reference);
    return e && record_of_edict(e) && !AW_ActorIsDead(e);
}
/* BODY-SEARCH-NOT-ACTOR-RECORD-70 (v0.0.71; aw_cstrip.h): a dead actor's body is searched through these hooks too, its
 * things its record's (OpenMW 0.51 mwclass/npc.cpp 846-855, creature.cpp 462 getContainerStore: the one inventory store
 * the scripts change, mwscript/containerextensions.cpp 158 and 271, and the window shows a dead actor's from,
 * mwgui/container.cpp 163-175). 1 while REFERENCE's loaded actor is dead. */
static int share_dead(unsigned reference){edict_t *e=share_edict(reference);return e && AW_ActorIsDead(e);}
/* what a save of v0.0.70 or before keeps of a body on the world change list (what was taken from it or put into it,
 * its levelled entries' rolls and their mark, under its reference) moved onto its record once, at its first search
 * (aw_actorstate.h AW_ActorBodyMerge), then dropped there: from then on the record is the body's one store. No room
 * for the list: kept as it is for the next search. */
static void body_merge(aw_actor_t *a,uint32_t reference){
    aw_share_item_t *c;int first,m,i,n=0,rolled=0,made;
    if(!aw_ledger_on || (m=AW_LedgerContentOf(&aw_ledger,reference,&first))<1)return;
    if(!(c=(aw_share_item_t *)AW_TryMalloc(sizeof(aw_share_item_t)*(unsigned long)m)))return;
    for(i=first;i<first+m;i++){
        const aw_ledger_content_t *e=&aw_ledger.content[i];
        if(e->item[0]=='*'){if(e->count>0)rolled=1;continue;}   /* the levelled entries' rolled mark, no item */
        Q_strcpy_bounded(c[n].id,e->item,sizeof(c[n].id));c[n].count=(int)e->count;c[n].row=0;c[n].equipped=0;n++;
    }
    made=AW_ActorBodyMerge(a,reference,c,n,rolled);
    free(c);
    AW_LedgerContentDrop(&aw_ledger,reference);
    Con_DPrintf("Body search: %lu's %d earlier changes moved onto its record (%d made%s)\n",(unsigned long)reference,n,made,
                rolled?", its levelled rolls for its own picks":"");
}
static int share_items(unsigned reference,aw_cstrip_entry_t *out,int max){
    aw_share_item_t *got;aw_actor_t *a=share_record(reference);int n,i;   /* the list on the heap, for the fill only */
    if(!a)return -1;
    if(share_dead(reference))body_merge(a,reference);   /* BODY-SEARCH-NOT-ACTOR-RECORD-70: an old save's body */
    if(max>AW_SHARE_MAX)max=AW_SHARE_MAX;
    if(max<1 || !(got=(aw_share_item_t *)AW_TryMalloc(sizeof(aw_share_item_t)*(unsigned long)max)))return 0;
    n=AW_ActorShareItems(a,reference,got,max);
    for(i=0;i<n;i++){Q_strcpy_bounded(out[i].id,got[i].id,sizeof(out[i].id));out[i].name[0]=0;out[i].count=got[i].count;}
    free(got);
    return n;
}
static int share_move(unsigned reference,const char *id,int count,int put,const char **why){
    aw_actor_t *a=share_record(reference);aw_inventory_item_t item;int moved,profit;int32_t carried;
    *why="item";
    if(!a || count<1 || !id || !AW_InventoryRead(id,&item))return 0;
    /* DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's words for what moves here, ended once on each way. Why once:
     * in the gold-only form (5b550223b) the take path ended its words twice (inside the branch and again after it);
     * harmless with one level of words, but once a cause can sit inside another (a script's or a service's), the second
     * end took the outer path's words too and the rest of that path printed "cause unknown". One end after the branches;
     * each early way out ends its own (tests/test_goldlog.py checks every way out of every path) */
    AW_TX_CAUSE(("%s %s %d %s, reference %u",share_dead(reference)?"a body's search:":"companion share:",
                   put?"put":"took",count,item.id,reference));
    if(put){
        carried=AW_StateGet(&aw_state,AW_ITEM,item.id);
        if(carried<count){*why="carry";AW_TX_CAUSE_END();return 0;}
        if(!(moved=AW_ActorShareGive(a,reference,item.id,count))){*why="kept";AW_TX_CAUSE_END();return 0;}
        AW_ItemAdd(&aw_state,item.id,-moved);
        if(carried==moved)AW_InventoryUnequip(&aw_state,item.id);   /* the last one given is no longer worn */
    }else{
        int have=AW_ActorShareCount(a,reference,item.id);
        if(count>have)count=have;
        if(count<1){*why="none";AW_TX_CAUSE_END();return 0;}
        if(!AW_ItemAdd(&aw_state,item.id,count)){*why="capacity";AW_TX_CAUSE_END();return 0;}
        moved=AW_ActorShareTake(a,reference,item.id,count);
        if(moved<count)AW_ItemAdd(&aw_state,item.id,moved-count);
        if(!moved){*why="kept";AW_TX_CAUSE_END();return 0;}
        aw_state.inventory.initialized=1;
    }
    AW_TX_CAUSE_END();
    AW_CombatEquipmentChanged();
    /* the profit is a living companion's share (BODY-SEARCH-NOT-ACTOR-RECORD-70: a body's search moves the same way,
     * without it, as OpenMW's container window over a dead actor does) */
    if(share_here(reference) && share_local(reference,SHARE_PROFIT,&profit))
        share_local_set(reference,SHARE_PROFIT,AW_CStripProfitAfter(profit,item.value,moved,put));
    AW_MwvmStateChanged();
    return moved;
}
static int share_profit(unsigned reference,int *value){return share_local(reference,SHARE_PROFIT,value);}
/* its load: the record's things and the ones kept for it (count x weight); its capacity Strength x fEncumbranceStrMult
 * (npc.cpp 1002-1010; a creature x 5, creature.cpp 571-575, the masters' fEncumbranceStrMult) */
static float share_load(unsigned reference,float *capacity){
    aw_actor_t *a=share_record(reference);float load;int i,count;uint32_t ref;char id[40];aw_inventory_item_t it;
    aw_move_settings_t m;
    *capacity=0;
    if(!a)return 0;
    AW_MoveSettingsDefault(&m);
    *capacity=AW_ActorStat(a,AWA_ATTRIBUTE+0)*(a->kind==1?5.0f:m.fEncumbranceStrMult);
    load=AW_ActorCarriedWeight(a);
    for(i=0;i<AW_SoldCount();i++)
        if(AW_SoldAt(i,&ref,id,sizeof(id),&count) && ref==reference && AW_InventoryRead(id,&it))load+=(float)count*it.weight;
    return load>0?load:0;
}
/* CORPSE-DISPOSE-MISSING-65 (aw_cstrip.h DISPOSABLE and DISPOSE; the rules of OpenMW 0.51 mwgui/container.cpp
 * onDisposeCorpseButtonClicked: a Persistent actor's body is refused with sDisposeCorpseFail, any other is deleted,
 * mwworld/worldimp.cpp deleteObject; our own code): the body of a dead actor goes for good, after the strip has taken
 * everything from it. A fight's body (an actor of the actors' change list): aw_actors.c AW_ActorsDispose, its row DEAD
 * and CLEARED so no join, return or load spawns it again (a Respawn-flagged or levelled one comes back by the game's
 * rule for a deleted reference), its script stopped as a leaving actor's is (leave_now). A body the game data
 * places dead (aw_corpse, no row of that list): deleted as SetDelete 1 deletes it (TAKEN on the world change list,
 * saved, hidden on every map, its script stopped after the frame's run: object_set_deleted). The actor's record keeps
 * its death: GetDeadCount, OnDeath and every quest check read the same as before. Cost: nothing until the button. */
static unsigned long corpses_disposed,corpses_kept;
static int share_disposable(unsigned reference){
    edict_t *e=share_edict(reference);
    return e && AW_ActorIsDead(e) && !(AW_PlacedRefFlags(reference)&AW_REFS_PERSISTENT);
}
static int share_dispose(unsigned reference){
    edict_t *e=share_edict(reference);int gone=1;
    if(!e || !AW_ActorIsDead(e))return 0;
    if(AW_PlacedRefFlags(reference)&AW_REFS_PERSISTENT){corpses_kept++;return -1;}
    if(is_actor(e)){
        if((gone=AW_ActorsDispose(e))!=1){corpses_kept+=gone<0;return gone;}
        AW_MwvmDetach(reference);   /* by its reference, before any script runs again */
        edict_refs_refresh();
    }else object_set_deleted(reference,1);
    corpses_disposed++;
    AW_MwvmStateChanged();
    Con_DPrintf("Dispose of Corpse: %u gone (%lu disposed of, %lu kept as Persistent)\n",reference,corpses_disposed,
                corpses_kept);
    return 1;
}
/* the Companion Share of E opened at once (no greeting to talk with: the Good Beast; dialogue.cpp 495-503); 1 opened */
int AW_MwscriptCompanionShare(edict_t *e){
    long v=0;
    if(!e || e->free || !AW_DialCompanionOffer(AW_MwscriptCompanionLocal(e,&v),v))return 0;
    return AW_CStripShareOpen(ref_of_edict(e),pr_strings+e->v.netname);
}
/* HITM: the held key of (HOLDER, ITEM), 0 none; the item of held key KEY, 0 none */
static uint32_t hitm_key(uint32_t holder,uint32_t item){
    uint32_t i;
    if(save_table(&save_hitm,"HITM",8)!=1)return 0;
    for(i=0;i<save_hitm.rows;i++){
        uint32_t k=be32(save_hitm.data+8*i);
        if((k&0xFFFFFFu)==holder && be32(save_hitm.data+8*i+4)==item)return k;
    }
    return 0;
}
static uint32_t hitm_item(uint32_t key){
    int lo=0,hi;
    if(save_table(&save_hitm,"HITM",8)!=1)return 0;
    hi=(int)save_hitm.rows;
    while(lo<hi){int mid=(lo+hi)/2;if(be32(save_hitm.data+8*mid)<key)lo=mid+1;else hi=mid;}
    return lo<(int)save_hitm.rows && be32(save_hitm.data+8*lo)==key?be32(save_hitm.data+8*lo+4):0;
}
/* the item instance behind an item's script instance REFERENCE: the player's (a carried key: HOLDER 0) or a placed
 * holder's (a held key); 1 named, 0 not an item's or not known */
static int item_of(uint32_t reference,uint32_t *holder,uint32_t *item){
    *holder=0;*item=0;
    if(CARRIED_REF(reference))*item=carried_name_of(reference);
    else if(AWB_HELD_KEY(reference)){*holder=AWB_HELD_HOLDER(reference);*item=hitm_item(reference);}
    return *item!=0;
}
static unsigned long locals_unnamed,locals_by_name;
/* SAVE-ITEM-INSTANCES-ONE-PER-KIND-66: the serial of the player's worn copy of kind ITEM (its id hash) when that copy
 * is an instance of its own (aw_state.h equipped_serial), else 0: the carried script runs for the worn copy, so its
 * values are saved under that copy's serial and never pass to another copy of the kind */
static uint32_t worn_serial(uint32_t item){
    int k;
    for(k=0;k<AW_INVENTORY_SLOTS;k++){
        const char *id=aw_state.inventory.equipped[k];
        if(id[0] && aw_state.inventory.equipped_serial[k] && AW_LedgerNameHash(id)==item)return aw_state.inventory.equipped_serial[k];
    }
    return 0;
}
/* a loaded save's value keyed by SERIAL: that copy must still be the player's, an instance under the serial and of kind
 * ITEM (else it was dropped, merged or given away: the value is left out, counted) */
static int serial_carried(uint32_t serial,uint32_t item){
    int j=AW_ItemInstFind(&aw_state,serial);const aw_item_inst_t *x;
    if(j<0 || !(x=AW_ItemInst(&aw_state,j)) || x->row<0 || x->row>=aw_state.items.count)return 0;
    return AW_LedgerNameHash(AW_ITEM_ID(&aw_state,x->row))==item;
}
/* one instance's values onto the list (only those that differ from 0, the start): an object's by its reference, a
 * global script's by its name, an item's (the player's worn one, or one a placed holder holds) by the item
 * (SAVE-ITEM-SCRIPT-LOCALS-66; it was not saved at all: MWSCRIPT-INVENTORY-HITONME-62 left the held ones out); each
 * value with its variable's key, its script with its layout signature (SAVE-SCRIPT-ROW-HINT-ONLY-65). Anything not
 * kept is counted, and the save is refused (script_export). */
static void locals_put(void *user,uint32_t reference,int script,int global,int running,const aw_mwcell_t *cells,int count){
    aw_ledger_t *l=(aw_ledger_t *)user;int i,n=0,first=1,ok,is_item;uint32_t h=0,holder=0,item=0;const uint32_t *keys=NULL;
    is_item=!global && (AWB_HELD_KEY(reference) || CARRIED_REF(reference));
    if(global && running!=AW_MwvmStartsAtLoad(script)){
        if(!(h=script_hash(script)) || !AW_LedgerScriptSet(l,h,script,running))locals_refused++;
    }
    for(i=0;i<count;i++){
        if(!cells[i].i)continue;
        if(!h && !(h=script_hash(script))){locals_refused++;return;}
        if(first){
            first=0;
            keys=locn_keys(script,&n);
            /* the file's names cannot be read (memory): the save would not know its variables: refused */
            if(save_locn.state==-2 || (keys && !AW_LedgerLayoutSet(l,h,AW_LedgerLayoutSignature(keys,n)))){
                locals_refused++;return;}
            if(is_item && !item_of(reference,&holder,&item)){locals_unnamed++;locals_refused++;return;}
        }
        if(is_item)ok=AW_LedgerItemLocalSet(l,holder,item,holder?0:worn_serial(item),h,script,i,keys && i<n?keys[i]:0,cells[i].i);
        else ok=AW_LedgerLocalNamed(l,global,global?h:reference,h,script,i,keys && i<n?keys[i]:0,cells[i].i);
        if(ok)locals_kept++;else locals_refused++;
    }
}
static void locals_export(aw_ledger_t *l){
    locals_kept=locals_refused=locals_unnamed=0;locn_now_script=-1;
    AW_LedgerLocalsClear(l);
    AW_MwvmLocalsEach(locals_put,l);
    script_names_done();
}
/* the row of a kept script: SAVE-SCRIPT-ROW-HINT-ONLY-65: the name hash decides, the row is a hint. The hint row when
 * it still has the name; else the one row of that name in this file (SCRH, one read; without it every row's name is
 * looked up), -1 when no row has it or two do (never mixed; tools/mwscript/awms.py refuses such a file) */
static int script_row(uint32_t hash,int hint){
    int i,n=AW_MwvmScriptCount(),found=-1;
    if(!hash)return -1;
    if(hint>=0 && hint<n && script_hash(hint)==hash)return hint;
    if(save_table(&save_scrh,"SCRH",4)==1 && save_scrh.rows==(uint32_t)n){
        for(i=0;i<n;i++)if(be32(save_scrh.data+4*i)==hash){if(found>=0)return -1;found=i;}
        return found;
    }
    for(i=0;i<n;i++)if(i!=hint && script_hash(i)==hash)return i;
    return -1;
}
/* where saved value (SLOT, NAME, VALUE) of the script named SCRIPT goes in row S now (aw_ledger.h AW_LedgerLocalSlot:
 * by the slot while the script's variables are as saved, else by its name), -1 dropped */
static int local_slot(const aw_ledger_t *l,uint32_t script,int s,int slot,uint32_t name,int32_t value,int32_t *out){
    uint32_t layout=0;int n=0,moved=0,at;const uint32_t *keys=locn_keys(s,&n);
    at=AW_LedgerLocalSlot(slot,name,value,AW_LedgerLayout(l,script,&layout),layout,keys,keys?n:AW_MwvmLocalCount(s),
                          out,&moved);
    if(at>=0 && moved)locals_by_name++;
    return at;
}
/* a loaded save's item values: the script instance key of (HOLDER, ITEM) in this build (the player's worn item: its
 * carried key, kept with its item for the next save; a placed holder's: its HITM row), 0 none; the player's item still
 * carried runs its script again, as it did when saved */
static uint32_t item_key(uint32_t holder,uint32_t item,int s){
    uint32_t key,low=item&0xFFFFFFu;int j;
    if(holder)return hitm_key(holder,item);
    key=CARRIED_KEY|(low?low:1u);
    if(!carried_name_add(key,item))return 0;
    for(j=0;j<aw_state.items.count;j++){
        const char *id=AW_ITEM_ID(&aw_state,j);
        if(AW_ITEM_ROW(&aw_state,j)->value>0 && AW_LedgerNameHash(id)==item){carried_add(id,s);break;}
    }
    return key;
}
static void locals_import(const aw_ledger_t *l){
    int i,s,slot;int32_t v;uint32_t key;
    locals_dropped=0;locals_by_name=0;locn_now_script=-1;
    AW_MwvmLocalsReset();      /* a new game's start; then what the list keeps (an older save: nothing) */
    for(i=0;i<l->script_count;i++){
        const aw_ledger_script_t *x=&l->script[i];
        if((s=script_row(x->script,x->hint))<0 || !AW_MwvmGlobalScriptSet(s,x->running))locals_dropped++;
    }
    for(i=0;i<l->local_count;i++){
        const aw_ledger_local_t *x=&l->local[i];
        if((s=script_row(x->script,x->hint))<0 || (slot=local_slot(l,x->script,s,x->slot,x->name,x->value,&v))<0 ||
           !(x->global?AW_MwvmGlobalScriptLocal(s,slot,(uint32_t)v):AW_MwvmLocalSet(x->key,s,slot,(uint32_t)v)))
            locals_dropped++;
    }
    /* the items' values (SAVE-ITEM-SCRIPT-LOCALS-66); one keyed by an instance serial (the worn copy's) is kept only
     * while that copy is still the player's instance of that kind (serial_carried); a placed holder's items have no
     * instances, so a serial there is dropped */
    for(i=0;i<l->item_local_count;i++){
        const aw_ledger_item_local_t *x=&l->item_local[i];
        if((x->serial && (x->holder || !serial_carried(x->serial,x->item))) || (s=script_row(x->script,x->hint))<0 ||
           (slot=local_slot(l,x->script,s,x->slot,x->name,x->value,&v))<0 || !(key=item_key(x->holder,x->item,s)) ||
           !AW_MwvmLocalSet(key,s,slot,(uint32_t)v))locals_dropped++;
    }
    if(save_locn.state==-2)Con_Printf("Saved script values: the variables' names unreadable (memory): restored by their slot.\n");
    if(locals_dropped || locals_by_name)
        Con_Printf("Saved script values: %lu restored by their variable's name in a changed script, %lu left out (their "
                   "script or variable is gone).\n",locals_by_name,locals_dropped);
    script_names_done();
}
void AW_CombatSheetsStore(void);   /* aw_combat.c; declared here: aw_combat.h is keyed by the CHIM world stage */
/* CELL-CHANGES-59 slice 6 (ACTOR-STATE-POOL-LIMITS-54): the changed actor records go into the world change list as
 * its RECORDS part ("AWAR"), held only until the save is written; the actor block keeps the dead counts. */
/* SAVE-EXPORT-FAILURE-ACCEPTED-65: 1 kept (or nothing to keep), 0 the save must not be written (a save without them
 * would bring every changed actor back as the game data has it: the dead alive again) */
static void *records_alloc(unsigned long bytes){return AW_TryMalloc(bytes);}
static int actor_records_export(aw_ledger_t *l){
    unsigned char *b;int need,ok;
    AW_LedgerRecordsSet(l,NULL,0);
    if(!AW_ActorStateReady())return 1;
    AW_CombatSheetsStore();   /* ACTOR-HEALTH-STATES-74 H2: a blow of this frame is in the save */
    if(!AW_ActorStateRecordsCopy(records_alloc,AW_LEDGER_RECORDS_MAX,&b,&need)){
        Con_Printf("Saved actor records could not be copied (too large or no memory).\n");return 0;}
    if(!b)return 1;
    ok=AW_LedgerRecordsSet(l,b,need);free(b);
    if(!ok)Con_Printf("Saved actor records could not be kept on the world change list.\n");
    return ok;
}
/* SAVE-EXPORT-FAILURE-ACCEPTED-65: every part that could not be kept is counted and named (aw_save.h
 * AW_SaveRefusePart); any = 0, the save is refused and the previous one stays */
static int script_export(aw_ledger_t *l){
    int g,i,n;const uint32_t *h;unsigned long globals=0,quests=0,topics=0;
    if(!actor_records_export(l)){AW_SaveRefusePart("the changed actor records");return 0;}
    if(!resident || !AW_MwvmLoaded())return 1;     /* not loaded: the tables stay as the last load left them */
    locals_export(l);
    if(locals_refused){
        Con_Printf("Saved script values: %lu could not be kept (%lu of them an item's whose item is not known).\n",
                   locals_refused,locals_unnamed);
        AW_SaveRefusePart(locals_unnamed?"the items' script values":"the scripts' values");
        AW_LedgerRecordsSet(l,NULL,0);return 0;}
    AW_LedgerValueClear(l,AW_LEDGER_GLOBALS);AW_LedgerValueClear(l,AW_LEDGER_QUESTS);
    global_names_load();
    for(g=0;g<AW_MwvmGlobalCount();g++){
        uint32_t now=AW_MwvmGlobalBits(g);
        if(now==AW_MwvmGlobalStart(g))continue;
        if(!global_names || !global_offsets || global_offsets[g]<0 ||
           !AW_LedgerValueSet(l,AW_LEDGER_GLOBALS,AW_LedgerNameHash(global_names+global_offsets[g]),(int32_t)now))globals++;
    }
    n=AW_MwvmTopicCount();
    for(i=0;topic_values && i<n;i++){
        int32_t v=host_journal_get(i);
        if(v && (!topic_names[topic_offsets[i]] ||
                 !AW_LedgerValueSet(l,AW_LEDGER_QUESTS,AW_LedgerNameHash(topic_names+topic_offsets[i]),v)))quests++;
    }
    /* the known topics by name: with topics known, an unreadable name table refuses the save (the topics as the last
     * load left them would be written as now: every topic learned since then lost) */
    if(known_topics && topic_rows>0){
        if((h=topic_hash_table())==NULL)topics++;
        else{
            AW_LedgerValueClear(l,AW_LEDGER_TOPICS);
            for(i=0;i<topic_rows;i++)
                if(AW_MwscriptTopicKnown(i) && !AW_LedgerValueSet(l,AW_LEDGER_TOPICS,h[i],1))topics++;
        }
    }
    if(globals+quests+topics){
        script_refused+=globals+quests+topics;
        Con_Printf("Saved script state could not be kept: %lu globals, %lu quest stages, %lu known topics.\n",
                   globals,quests,topics);
        AW_SaveRefusePart(globals?"the scripts' globals":quests?"the quest stages":"the known topics");
        AW_LedgerRecordsSet(l,NULL,0);return 0;}
    return 1;
}
static void script_import(const aw_ledger_t *l){
    int g,i,n;int32_t v;const uint32_t *h;
    /* slice 6: the changed actor records of the save (after the actor block's dead counts and any records an older
     * save had there), then the bytes go */
    if(l->records_bytes){
        if(AW_MwscriptActors() && !AW_ActorStateImportRecords(l->records,l->records_bytes))
            Con_Printf("Saved actor records unreadable: changed actors start from the game data.\n");
        orders_live=1;orders_cursor=0;   /* the save's fight orders: the first pass looks (and rests when there are none) */
        AW_LedgerRecordsSet((aw_ledger_t *)l,NULL,0);
    }
    if(!resident || !AW_MwvmLoaded())return;     /* load() applies the list when the scripts come */
    chargen_synced=0x7fffffff;   /* OPENING-REGRESSION-64: after the save's globals, the engine's CharGenState goes in */
    time_kept=0;   /* MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69: the save's clock goes into the time globals */
    global_names_load();
    for(g=0;g<AW_MwvmGlobalCount();g++){
        uint32_t bits=AW_MwvmGlobalStart(g);
        if(global_names && global_offsets && global_offsets[g]>=0 &&
           AW_LedgerValue(l,AW_LEDGER_GLOBALS,AW_LedgerNameHash(global_names+global_offsets[g]),&v))bits=(uint32_t)v;
        AW_MwvmGlobalSetBits(g,bits);
    }
    n=AW_MwvmTopicCount();
    for(i=0;topic_values && i<n;i++){
        int32_t story=AW_StateGet(&aw_state,AW_JOURNAL,topic_names+topic_offsets[i]);
        topic_values[i]=AW_LedgerValue(l,AW_LEDGER_QUESTS,AW_LedgerNameHash(topic_names+topic_offsets[i]),&v)?v:0;
        if(story>topic_values[i])topic_values[i]=story;   /* an older save's 32-slot journal, migrated */
    }
    if(l->value_count[AW_LEDGER_TOPICS] && (h=topic_hash_table())!=NULL){   /* else the actor block's AWKT stands */
        memset(known_topics,0,(size_t)topic_bytes);
        for(i=0;i<topic_rows;i++)if(AW_LedgerValue(l,AW_LEDGER_TOPICS,h[i],NULL))topic_mark(i);   /* a load: no event line */
    }
    locals_import(l);
    AW_MwvmStateChanged();
}
/* SAVE-LOAD-EQUIVALENCE-REGRESSION-76: the scripts' state as it is now, for dbg savecheck list (aw_savecmd.c, which
 * declares it). The live values, never the world change list's copies: those are filled only by a save's export
 * (script_export) and a load's import, so between two saves they show the last of them. WHAT: 1 the globals that differ
 * from their start, by name (a short or long as v=, a float as f= to three places); 2 the quest indices set, by the
 * quest's name; 3 the known topics, by name; 4 every instance's values that differ from 0 (REFERENCE:SCRIPT:SLOT, a
 * global script's global:SCRIPT:SLOT; b= the value's bits, var= its variable's name hash of the file's LOCN table, 0
 * when the file names none) and the global scripts whose running state differs from their start (running:SCRIPT), as
 * a save keeps them (locals_put). OUT gets each entry's key and fields; the count, -1 when the scripts are not loaded.
 * Read only: the names come from the file as the console's own reads take them, and the LOCN table is let go after. */
typedef struct {void (*out)(void *user,const char *key,const char *fields);void *user;int count;} check_list_t;
static void check_list_locals(void *user,uint32_t reference,int script,int global,int running,const aw_mwcell_t *cells,
                              int count){
    check_list_t *c=(check_list_t *)user;char name[64],key[112],fields[48];int i,n=0,first=1;const uint32_t *keys=NULL;
    if(!read_string(AW_MwvmScriptName(script),name,sizeof(name)))snprintf(name,sizeof(name),"#%d",script);
    if(global && running!=AW_MwvmStartsAtLoad(script)){
        snprintf(key,sizeof(key),"running:%.63s",name);snprintf(fields,sizeof(fields),"v=%d",running);
        c->out(c->user,key,fields);c->count++;
    }
    for(i=0;i<count;i++){
        if(!cells[i].i)continue;
        if(first){first=0;keys=locn_keys(script,&n);}
        if(global)snprintf(key,sizeof(key),"global:%.63s:%d",name,i);
        else snprintf(key,sizeof(key),"%lu:%.63s:%d",(unsigned long)reference,name,i);
        snprintf(fields,sizeof(fields),"b=%08lx var=%08lx",(unsigned long)(uint32_t)cells[i].i,
                 (unsigned long)(keys && i<n?keys[i]:0u));
        c->out(c->user,key,fields);c->count++;
    }
}
int AW_MwhostCheckList(int what,void (*out)(void *user,const char *key,const char *fields),void *user);
int AW_MwhostCheckList(int what,void (*out)(void *user,const char *key,const char *fields),void *user){
    check_list_t c;char key[112],fields[48],name[80];int g,i,n,type;
    if(!out || !resident || !AW_MwvmLoaded())return -1;
    c.out=out;c.user=user;c.count=0;
    if(what==1){
        global_names_load();
        for(g=0;g<AW_MwvmGlobalCount();g++){
            uint32_t now=AW_MwvmGlobalBits(g);
            if(now==AW_MwvmGlobalStart(g))continue;
            type=0;AW_MwvmGlobalName(g,&type);
            if(global_names && global_offsets && global_offsets[g]>=0)
                snprintf(key,sizeof(key),"global:%.100s",global_names+global_offsets[g]);
            else snprintf(key,sizeof(key),"global:#%d",g);
            if(type==2){float f;memcpy(&f,&now,sizeof(f));snprintf(fields,sizeof(fields),"f=%.3f",(double)f);}
            else snprintf(fields,sizeof(fields),"v=%ld",(long)(int32_t)now);
            out(user,key,fields);c.count++;
        }
    }else if(what==2){
        n=AW_MwvmTopicCount();
        for(i=0;topic_values && topic_names && topic_offsets && i<n;i++){
            int32_t v=host_journal_get(i);
            if(!v)continue;
            snprintf(key,sizeof(key),"index:%.100s",topic_names+topic_offsets[i]);
            snprintf(fields,sizeof(fields),"v=%ld",(long)v);
            out(user,key,fields);c.count++;
        }
    }else if(what==3){
        for(i=0;i<topic_rows;i++){
            if(!AW_MwscriptTopicKnown(i))continue;
            if(!AW_MwscriptTopicName(i,name,sizeof(name)))snprintf(name,sizeof(name),"#%d",i);
            snprintf(key,sizeof(key),"topic:%.100s",name);
            out(user,key,"known=1");c.count++;
        }
    }else if(what==4){
        locn_now_script=-1;
        AW_MwvmLocalsEach(check_list_locals,&c);
        script_names_done();
        locn_now_script=-1;
    }
    return c.count;
}
static void put_u32(unsigned char *p,unsigned long v){p[0]=(unsigned char)(v>>24);p[1]=(unsigned char)(v>>16);p[2]=(unsigned char)(v>>8);p[3]=(unsigned char)v;}
/* MAP-EXPLORED-SAVE-BLOCK-66: the explored map in a section of its own (aw_save.h feature 4096), as long as it needs,
 * so it never refuses a save; an export short of room writes what fits and says what it left out */
static int explored_encode(unsigned char *out,int capacity){
    int n=AW_MapFogExport(out,capacity),cells,rooms;
    if(out){
        AW_MapFogLeftOut(&cells,&rooms);
        if(cells || rooms)Con_Printf("Explored map: %d cells and %d rooms did not fit the save and were not kept.\n",cells,rooms);
    }
    return n;
}
static void explored_import(const unsigned char *p,int bytes){
    if(AW_MapFogImport(p,bytes)<0)Con_Printf("Saved explored map unreadable: the map starts unexplored.\n");
}
/* SAVE-EXPORT-FAILURE-ACCEPTED-65 (the save contract's rule 4): a part of the actor block that cannot be written names
 * itself (aw_save.h AW_SaveRefusePart), so the refused save's one line says which part, never "the actor block"; the
 * block's writer retries a short block with a bigger one first (aw_save.c), and clears the name when that succeeds */
#define ACTOR_PART(call,name) do{int part_=(call);if(part_<0){AW_SaveRefusePart(name);return -1;}t+=part_;}while(0)
/* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76 (v0.0.76): the ids of the actor table rows the save names (aw_actorstate.h
 * IDS): the changed records' (their bases, items, spells and worn items), the dead counts', the player's spell changes'
 * and the world change list's levelled picks'; the bytes, 0 none, -1 too small, -2 no memory */
static int actor_ids_export(unsigned char *out,int capacity){
    int i,n=0,*extra=NULL,bytes;
    if(!AW_ActorStateReady())return 0;
    for(i=0;i<aw_ledger.actor_count;i++)if(aw_ledger.actor[i].pick>1)n++;
    if(n && !(extra=(int *)AW_TryMalloc(sizeof(int)*(unsigned long)n)))return -2;
    for(i=n=0;i<aw_ledger.actor_count;i++)if(aw_ledger.actor[i].pick>1)extra[n++]=aw_ledger.actor[i].pick-2;
    bytes=AW_ActorStateIdsExport(out,capacity,extra,n);
    free(extra);
    return bytes;
}
static int actors_export(unsigned char *out,int capacity){
    /* slice 6: the dead counts only; the changed records are in the world change list (actor_records_export) */
    int n=AW_ActorStateReady()?AW_ActorStateExportCounts(out,capacity):0,s,t;
    if(n<0){AW_SaveRefusePart("the dead counts");return n;}
    if((s=AW_StandingExport(out+n,capacity-n))<0){AW_SaveRefusePart("the factions' standing");return -1;}
    t=6+topic_bytes;
    if(n+s+t+8>capacity){AW_SaveRefusePart("the known topics");return -1;}
    memcpy(out+n+s,"AWKT",4);out[n+s+4]=(unsigned char)(topic_rows>>8);out[n+s+5]=(unsigned char)topic_rows;
    if(topic_bytes)memcpy(out+n+s+6,known_topics,topic_bytes);
    ACTOR_PART(AW_EffectsExport(out+n+s+t,capacity-n-s-t-8),"the active spell effects");       /* SPELL-EFFECTS-57 */
    ACTOR_PART(AW_SoldExport(out+n+s+t,capacity-n-s-t-8),"the things sold to merchants");       /* AWSL, BARTER-SOLD-ITEM-LOST-58 */
    ACTOR_PART(AW_MadeExport(out+n+s+t,capacity-n-s-t-8),"the made spells and items");          /* AWMD, AWEN */
    ACTOR_PART(AW_GemsExport(out+n+s+t,capacity-n-s-t-8),"the filled soul gems");               /* AWSG */
    ACTOR_PART(AW_DialReactionsExport(out+n+s+t,capacity-n-s-t-8),"the faction reactions");     /* AWFR, the scripts' changes */
    ACTOR_PART(AW_RevealedExport(out+n+s+t,capacity-n-s-t-8),"the places revealed on the map"); /* AWMP, ShowMap */
    /* the explored map (AWFG) is no longer here: a section of its own (MAP-EXPLORED-SAVE-BLOCK-66, explored_encode);
     * the import below still reads it from the block of a v0.0.66-dev save */
    ACTOR_PART(AW_DialHeardExport(out+n+s+t,capacity-n-s-t-8),"the journal's topic pages");    /* AWTP */
    ACTOR_PART(forced_export(out+n+s+t,capacity-n-s-t-8),"the forced sneak");                   /* AWFS, v0.0.62, the fade too */
    ACTOR_PART(AW_WeatherScriptSave(out+n+s+t,capacity-n-s-t-8),"the scripted weather");        /* AWWR, v0.0.62 */
    ACTOR_PART(AW_CrimeActorsExport(out+n+s+t,capacity-n-s-t-8),"the crime marks");             /* AWCR, v0.0.62, pursuers too */
    ACTOR_PART(forced_run_export(out+n+s+t,capacity-n-s-t-8),"the forced run");                 /* AWRN, v0.0.63 */
    ACTOR_PART(were_export(out+n+s+t,capacity-n-s-t-8),"the werewolf state");                   /* AWWF, v0.0.63 */
    ACTOR_PART(AW_MoverExport(out+n+s+t,capacity-n-s-t-8),"the moved placements");              /* AWMV, v0.0.63, the scripts' */
    /* SAVE-MADE-RECORDS-64-CAP-66: the made things and gems past the 255 the first blocks hold (AWM2/AWE2, AWG2), before
     * the packages, whose reader takes the rest of the block; an older reader stops here and loses the packages alone */
    ACTOR_PART(AW_MadeExportMore(out+n+s+t,capacity-n-s-t-8),"the made spells and items past 255");
    ACTOR_PART(AW_GemsExportMore(out+n+s+t,capacity-n-s-t-8),"the filled soul gems past 255");
    ACTOR_PART(AW_RevealedExportMore(out+n+s+t,capacity-n-s-t-8),"the places revealed on the map past 255");   /* AWP2 */
    ACTOR_PART(AW_CrimeActorsExportMore(out+n+s+t,capacity-n-s-t-8),"the crime marks past 255");              /* AWC2 */
    /* PLAYER-SPELLS-NOT-SAVED-70 (v0.0.70): the player's spell changes (AWPL), before the packages' block */
    ACTOR_PART(AW_ActorStateReady()?AW_ActorPlayerSpellsExport(out+n+s+t,capacity-n-s-t-8):0,"the player's spells");
    /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (v0.0.70): each Corprus' worsenings and next due (AWCO; none: no block) */
    ACTOR_PART(AW_SpellStoreCorprusExport(out+n+s+t,capacity-n-s-t-8),"the Corprus stages");
    /* ENCHANTING-61 (v0.0.73): the charges other actors' enchanted items have left (AWNC; none spent: no block) */
    ACTOR_PART(AW_ChargesExport(out+n+s+t,capacity-n-s-t-8),"the charges of other actors' items");
    /* TRANSACTIONS-AS-ORIGINAL-75 (v0.0.75): the merchants' gold and their restock minutes (AWGP; none: no block) */
    ACTOR_PART(AW_GoldPoolExport(out+n+s+t,capacity-n-s-t-8),"the merchants' gold");
    /* JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67 (v0.0.76): the topic pages' entries as said (AWTF, its own version byte and
     * length; none kept: no part), read after the pages (AWTP); a reader older than it stops here and loses the
     * packages alone */
    ACTOR_PART(AW_DialHeardExportSaid(out+n+s+t,capacity-n-s-t-8),"the journal's topic pages as said");
    if(aw_mwscript_packages_export)   /* the actors' travel and follow packages (aw_ambient.c, SAVEGAME-COMPLETE-57) */
        ACTOR_PART(aw_mwscript_packages_export(out+n+s+t,capacity-n-s-t-8),"the actors' travel and follow packages");
    /* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76 (v0.0.76): last in the tail, closed by its own length and "AWID", the ids of
     * the rows the save names, so a later build reads the records, dead counts and picks by record id. A reader older
     * than it gives the packages (AWPK takes the rest of the tail) the ids' bytes too and leaves the packages out. A
     * block at the most a save holds without room for them, or no memory for them: the save goes without, said. */
    {   int ids=actor_ids_export(out+n+s+t,capacity-n-s-t-8);
        if(ids==-1 && capacity<AW_SAVE_ACTOR_MAX_BYTES){AW_SaveRefusePart("the actor table's ids");return -1;}
        if(ids<0){
            Con_Printf("Saved actor table ids left out (%s): a later build drops this save's changed actors.\n",
                       ids==-1?"the actor block is full":"no memory");
            ids=0;
        }
        t+=ids;
    }
    put_u32(out+n+s+t,(unsigned long)(s+t));memcpy(out+n+s+t+4,"AWTR",4);
    return n+s+t+8;
}
#undef ACTOR_PART
/* PLAYER-FORTIFY-END-AS-DAMAGE-61: after a load, with the save's effects in the pool, the attributes of a save that
 * holds no stat parts (aw_character.h skill_parts_saved: one made before they were kept apart, or one with no damage and
 * no skill effect, where this changes nothing). The rule before took the record's one number apart by guess: a
 * Fortify Attribute's end was kept as a modifier raised for good with as much damage, and a Drain that a Fortify
 * outweighed lost its damage. Each attribute keeps its value (modifier - damage); its damage is raised to what its
 * running Drain and Absorb entries took, as far as the modifier falls short of the race's, the birthsign's and the
 * running Fortify entries' share; then a modifier past that share goes with as much damage as is more than the running
 * Drain entries' (a Restore no longer lifts the attribute past its value for good). Counted for dbg cast resist.
 * A save that holds the parts: the skills' parts as saved belong to the effects just read (player_record keeps them,
 * once: a later New Game or load works them out again). */
static void player_parts_loaded(void){
    short fortify[AW_EFFECTS_DAMAGE_STATS],drain[AW_EFFECTS_DAMAGE_STATS];int i,changed=0;
    if(aw_character.skill_parts_saved){
        aw_character.skill_parts_saved=0;aw_character.skill_mod_generation=AW_EffectsGeneration();return;}
    if(!aw_character.valid || aw_character.race<0 || aw_character.race>=aw_race_count ||
       aw_character.birth<0 || aw_character.birth>=aw_birth_count)return;
    AW_EffectsStatParts(AW_ACTOR_PLAYER_REF,fortify,drain);
    for(i=0;i<8;i++){
        int share=aw_races[aw_character.race].modifiers[i]+aw_births[aw_character.birth].modifiers[i]+fortify[i];
        int m=aw_character.modifiers[i],d=aw_character.damage[i],lost=drain[i]-d,r;
        if(lost>share-m)lost=share-m;
        if(lost>0){m+=lost;d+=lost;}
        r=m-share;
        if(r>d-drain[i])r=d-drain[i];
        if(r>0){m-=r;d-=r;}
        if(m!=aw_character.modifiers[i]){aw_character.modifiers[i]=(short)m;aw_character.damage[i]=(short)d;changed=1;}
    }
    if(changed)parts_converted++;
}
static void actors_import(const unsigned char *data,int bytes){
    int actors=bytes,player_spells_bytes=0,corprus_bytes=0;const unsigned char *player_spells=NULL,*corprus_saved=NULL;
    forced_reset();V_ScreenFade(0,0);   /* MWSCRIPT-GAP-FUNCTIONS-62: an older save has no AWFS block: none, unfaded */
    memset(follower_hits,0,sizeof(follower_hits));   /* GUARDS-FIGHT-EACH-OTHER-65: never saved (creaturestats.cpp 524) */
    AW_SpellStoreReset();               /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: no Corprus of the last game (New Game too) */
    AW_MoverReset();                    /* WORLD-BUTTONS-62: every scripted mover at its start until the AWMV block */
    AW_CombatLastHitReset();            /* MWSCRIPT-INVENTORY-HITONME-62: no blow of the last game is remembered */
    AW_WeatherScriptClear();            /* MWSCRIPT-COMPLETE-LANDMARK: no region's weather changed by a script */
    carried_reset();                     /* the carried items' scripts run again from their next equipping */
    AW_StandingReset();AW_CrimeActorsReset();AW_EffectsReset();AW_SoldReset();AW_MadeReset();AW_GemsReset();AW_DialReactionsReset();AW_RevealedReset();AW_MapFogReset();AW_DialHeardReset();
    AW_ChargesReset();                  /* ENCHANTING-61: every other actor's item full until the save's AWNC says (New Game too) */
    AW_GoldPoolReset();                 /* TRANSACTIONS-AS-ORIGINAL-75: every merchant at its record's gold until AWGP says */
    if(aw_mwscript_packages_import)aw_mwscript_packages_import(NULL,0);   /* none until the save's block says */
    if(topic_bytes)memset(known_topics,0,topic_bytes);
    if(data && bytes>=8 && !memcmp(data+bytes-4,"AWTR",4)){
        unsigned long tail=((unsigned long)data[bytes-8]<<24)|((unsigned long)data[bytes-7]<<16)|
                           ((unsigned long)data[bytes-6]<<8)|data[bytes-5];
        if(tail<=(unsigned long)(bytes-8)){
            const unsigned char *p=data+bytes-8-tail;int s,ids=AW_ActorStateIdsBytes(data,bytes-8);
            actors=(int)(bytes-8-tail);
            /* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76: the ids last in the tail (read by save_actor_ids): the parts end
             * before them, so the packages keep their own length */
            if(ids>0 && (unsigned long)ids<=tail)tail-=(unsigned long)ids;
            s=p[0]=='A' && tail>=12?12+38*p[5]:0;
            if(s>0 && p[4]==2)s+=8;   /* AWPS2 (v0.0.62, CRIME-59): the crimes' numbers after the factions */
            if(s<=0 || (unsigned long)s>tail || !AW_StandingImport(p,s))Con_Printf("Saved standing unreadable: it starts empty.\n");
            else if(tail-s>=6 && !memcmp(p+s,"AWKT",4)){
                int rows=(p[s+4]<<8)|p[s+5],nb=(rows+7)/8;unsigned long rest;
                /* slice 7: a save of other game data keeps its topics by name only (the list's TOPICS), never by row */
                if(aw_save_migrating)Con_Printf("Saved topic bits by row left out: the save is of other game data.\n");
                else if(rows==topic_rows && (unsigned long)(s+6+nb)<=tail && nb==topic_bytes){if(nb)memcpy(known_topics,p+s+6,nb);}
                else Con_Printf("Saved topics belong to other game data: none known.\n");
                rest=(unsigned long)(s+6+nb);
                /* the active spell effects after it (v0.0.57; a save without them: none active), then the actors'
                 * travel and follow packages (AWPK; a save without them: none) */
                if(rest+6<=tail && !memcmp(p+rest,"AWEF",4)){
                    /* SAVE-EFFECTS-BLOCK-SIZE-61: 10 bytes an effect in a version 1 block (v0.0.57), 16 in version 2
                     * (v0.0.61); read as 10, every save with an effect active lost its effects and the blocks after */
                    int fx=AW_EffectsBlockBytes(p+rest,tail-rest);
                    if(fx<0 || !AW_EffectsImport(p+rest,fx))Con_Printf("Saved spell effects unreadable: none active.\n");
                    if(fx>0)rest+=(unsigned long)fx;   /* not taken, its size known: what is saved after it still loads */
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWSL",4)){   /* things sold to merchants (v0.0.58) */
                    int k=AW_SoldImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved merchants' bought things unreadable: none kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+10<=tail && !memcmp(p+rest,"AWMD",4)){   /* made spells and enchanted items (v0.0.58) */
                    int k=AW_MadeImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved made spells and enchanted items unreadable: none kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+5<=tail && !memcmp(p+rest,"AWSG",4)){   /* filled soul gems (v0.0.58) */
                    int k=AW_GemsImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved soul gems unreadable: none filled.\n");else rest+=(unsigned long)k;
                }
                if(rest+5<=tail && !memcmp(p+rest,"AWFR",4)){   /* faction reaction changes (v0.0.58) */
                    int k=AW_DialReactionsImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved faction reactions unreadable: the game's own.\n");else rest+=(unsigned long)k;
                }
                if(rest+5<=tail && !memcmp(p+rest,"AWMP",4)){   /* places revealed by ShowMap (v0.0.58) */
                    int k=AW_RevealedImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved revealed places unreadable: none kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWFG",4)){   /* the map's explored land (v0.0.66) */
                    int k=AW_MapFogImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved explored map unreadable: the map starts unexplored.\n");else rest+=(unsigned long)k;
                }
                if(rest+8<=tail && !memcmp(p+rest,"AWTP",4)){   /* the journal's topic pages (v0.0.58) */
                    int k=AW_DialHeardImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved journal topic pages unreadable: none kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+11<=tail && !memcmp(p+rest,"AWFS",4)){   /* the forced sneak and the fade (v0.0.62) */
                    int k=forced_import(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved forced sneak and fade unreadable: none kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+5<=tail && !memcmp(p+rest,"AWWR",4)){   /* the scripts' region weather (v0.0.62) */
                    int k=AW_WeatherScriptLoad(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved region weather of the scripts unreadable: the game's own.\n");
                    else rest+=(unsigned long)k;
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWCR",4)){   /* the NPCs' crime marks and pursuers (v0.0.62) */
                    int k=AW_CrimeActorsImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved crime marks unreadable: none kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+7<=tail && !memcmp(p+rest,"AWRN",4)){   /* the forced run (v0.0.63) */
                    int k=forced_run_import(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved forced run unreadable: none kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+79<=tail && !memcmp(p+rest,"AWWF",4)){   /* the werewolf state (v0.0.63) */
                    int k=were_import(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved werewolf state unreadable: none kept.\n");else rest+=(unsigned long)k;
                    if(k>=0 && (were.player || were_npc_n))claw_global_find();   /* at the load, not in a fight's frame */
                }
                if(rest+7<=tail && !memcmp(p+rest,"AWMV",4)){   /* the scripts' moved placements (v0.0.63) */
                    int k=AW_MoverImport(p+rest,(int)(tail-rest));
                    if(k<0){AW_MoverReset();Con_Printf("Saved moved objects unreadable: they stand where the game put them.\n");}
                    else rest+=(unsigned long)k;
                }
                if(rest+12<=tail && !memcmp(p+rest,"AWM2",4)){   /* made spells and items past 255 (v0.0.66) */
                    int k=AW_MadeImportMore(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved made spells and enchanted items past the first 255 unreadable: those are not kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWG2",4)){   /* filled soul gems past 255 (v0.0.66) */
                    int k=AW_GemsImportMore(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved soul gems past the first 255 unreadable: those are not kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWP2",4)){   /* revealed places past 255 (v0.0.66) */
                    int k=AW_RevealedImportMore(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved revealed places past the first 255 unreadable: those are not kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWC2",4)){   /* crime marks past 255 (v0.0.66) */
                    int k=AW_CrimeActorsImportMore(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved crime marks past the first 255 unreadable: those are not kept.\n");else rest+=(unsigned long)k;
                }
                if(rest+8<=tail && !memcmp(p+rest,"AWPL",4)){   /* the player's spells (v0.0.70): put back below */
                    int k=AW_ActorPlayerSpellsBytes(p+rest,tail-rest);
                    if(k<0)Con_Printf("Saved player spells unreadable: only character creation's are known.\n");
                    else{player_spells=p+rest;player_spells_bytes=k;rest+=(unsigned long)k;}
                }
                if(rest+8<=tail && !memcmp(p+rest,"AWCO",4)){   /* the Corprus stages (v0.0.70): put back below */
                    int k=AW_SpellStoreCorprusBytes(p+rest,tail-rest);
                    if(k<0)Con_Printf("Saved Corprus stages unreadable: a Corprus starts again from its first stage.\n");
                    else{corprus_saved=p+rest;corprus_bytes=k;rest+=(unsigned long)k;}
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWNC",4)){   /* the other actors' items' charges (v0.0.73, ENCHANTING-61) */
                    int k=AW_ChargesImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved charges of other actors' items unreadable: their items are full.\n");
                    else{
                        rest+=(unsigned long)k;
                        /* by reference and item row: a save of other game data keeps none (its rows are not these),
                         * nor one of another actor table (SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76: not yet mapped) */
                        if(aw_save_migrating){AW_ChargesReset();Con_Printf("Saved charges of other actors' items left out: the save is of other game data.\n");}
                        else if(AW_ActorStateRemapOpen()){AW_ChargesReset();Con_Printf("Saved charges of other actors' items left out: the save is of another actor table.\n");}
                    }
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWGP",4)){   /* the merchants' gold (v0.0.75, TRANSACTIONS-AS-ORIGINAL-75) */
                    int k=AW_GoldPoolImport(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved merchants' gold unreadable: every merchant has its record's gold.\n");
                    else{
                        rest+=(unsigned long)k;
                        /* by reference: a save of other game data keeps none (its references are not these) */
                        if(aw_save_migrating){AW_GoldPoolReset();Con_Printf("Saved merchants' gold left out: the save is of other game data.\n");}
                    }
                }
                if(rest+9<=tail && !memcmp(p+rest,"AWTF",4)){   /* the topic pages' entries as said (v0.0.76) */
                    int k=AW_DialHeardImportSaid(p+rest,(int)(tail-rest));
                    if(k<0)Con_Printf("Saved journal topic pages as said unreadable: they read with the values of now.\n");
                    else rest+=(unsigned long)k;
                }
                if(rest+6<=tail && !memcmp(p+rest,"AWPK",4) && aw_mwscript_packages_import &&
                   !aw_mwscript_packages_import(p+rest,(int)(tail-rest)))Con_Printf("Saved actor packages unreadable: none kept.\n");
            }
        }
    }
    if(data)player_parts_loaded();   /* PLAYER-FORTIFY-END-AS-DAMAGE-61: the saved effects are in now (a save's) */
    /* the fight orders go with the records (a New Game: none; a save: its own, through the world change list's records) */
    orders_kept=orders_taken=orders_dropped=0;orders_cursor=0;orders_clock=0;orders_live=1;
    if(!AW_MwscriptActors())return;
    if(!AW_ActorStateImport(data,actors))Con_Printf("Saved actor records unreadable: actors start from the game data.\n");
    /* PLAYER-SPELLS-NOT-SAVED-70: the emptied pool's player record takes the saved spell changes (rows of the game
     * data the save was made with: a save of other game data keeps only what character creation gives, unless its ids
     * name the rows: then each as this table's row of the same spell id, SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76) */
    if(player_spells && (!aw_save_migrating || AW_ActorStateRemapOpen()) &&
       !AW_ActorPlayerSpellsImport(player_spells,player_spells_bytes))
        Con_Printf("Saved player spells unreadable: only character creation's are known.\n");
    /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: the Corprus stages, by reference and spell row (the same game data's and
     * actor table's: another table's rows are not mapped yet) */
    if(corprus_saved && !aw_save_migrating && !AW_ActorStateRemapOpen() &&
       !AW_SpellStoreCorprusImport(corprus_saved,corprus_bytes))
        Con_Printf("Saved Corprus stages unreadable: a Corprus starts again from its first stage.\n");
    else if(corprus_saved && !aw_save_migrating && AW_ActorStateRemapOpen())
        Con_Printf("Saved Corprus stages left out: the save is of another actor table.\n");
    /* OWN-LIST-REGEN-NOT-ACTING-70: the loaded records were not made from their bases, so their own lists' regenerations
     * are read again here (the table was emptied above; nothing of them is saved: they are the game data's) */
    (void)AW_SpellStoreRegenRebuild();
}
/* NEWGAME-STATE-RESET-62 (the reset registry, aw_reset.h; registered in aw_loadfail.c): the scripts' whole session as a
 * fresh start has it. The interpreter is loaded again from the kept file (every instance, local, timer and running
 * script gone, the globals at their start values), the journal topics forgotten, the session tables a save load
 * resets (standing and crime, effects, sold, made, gems, faction reactions, revealed places, topic pages, forced
 * sneak and fade, the actors' packages and changed actor records: actors_import with no save), and the object state
 * of this session dropped (the old fixed table, the hidden edicts, the reference cache); the next map attaches anew.
 * A menu New Game used to keep all of it (only the globals were set again from the cleared list), so a second game's
 * scripts ran on with the first game's instances: the Census office's lights out, its items not to be taken. */
void AW_MwscriptNewGameReset(void){
    actors_import(NULL,0);
    chargen_synced=0x7fffffff;   /* the interpreter starts again from its start values: the engine's value goes in */
    time_kept=0;   /* MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69: and the new game's clock into the time globals */
    if(resident && AW_MwvmLoaded()){
        if(!AW_MwvmLoad(resident,resident_bytes,&host)){free(resident);resident=NULL;load_failed=0;}
        else AW_MwscriptResultsPrepare();
        if(topic_values && topic_offsets)memset(topic_values,0,sizeof(int32_t)*(size_t)AW_MwvmTopicCount());
    }
    if(topic_bytes && known_topics)memset(known_topics,0,topic_bytes);
    object_count=0;hidden_count=0;edict_ref_count=0;leaving_count=0;crossing_count=0;
    nremoved=0;nlevelled=0;npcadd=0;last_taken=0;   /* MWSCRIPT-UNPLACED-ATTACH-62: nothing of the old game queued */
    memset(knocks,0,sizeof(knocks));player_diseased=-1;
    map_model=script_model=NULL;map_name[0]=0;
    arrival_flash_until=0;arrival_flash_moved=0;   /* DIVINE-ALMSIVI-INTERVENTION-74: no look of the old game's leave */
    /* SUMMONED-CREATURES-62: no summon of the old game, no hit attempt record, no friendly hits (their edicts went with
     * the old map; their placed rows go here) */
    {int sm;for(sm=0;sm<SUMMONS;sm++)if(summons[sm].used)AW_ActorsPlacedForget(summons[sm].key);}
    memset(summons,0,sizeof(summons));summon_player_hit=0;summon_player_hit_num=0;summon_foe_clock=0;
}
/* the scripts' state for the reset check, the same whether the file is loaded yet or not (a fresh start has not
 * loaded it): the globals that differ from their start values and the topics known. The instance count is left out:
 * a loaded interpreter starts its global scripts at once (seen 7 November 2026: it always differed from the boot). */
unsigned long AW_MwscriptDigest(void){
    unsigned long h=2166136261UL,changed=0,known=0;int g,i;
    for(g=0;g<AW_MwvmGlobalCount();g++)if(AW_MwvmGlobalBits(g)!=AW_MwvmGlobalStart(g))changed++;
    for(i=0;known_topics && i<topic_bytes;i++)if(known_topics[i])known++;
    h=((h^changed)*16777619UL)&0xffffffffUL;
    h=((h^known)*16777619UL)&0xffffffffUL;
    /* the werewolf form, its kept stats and kills (WEREWOLF-BODY-63): none at a fresh start; New Game clears them
     * (actors_import -> forced_reset), the robe goes with the inventory (story and globals) */
    h=((h^(unsigned long)((were.player?1:0)|(were.kept?2:0)|((unsigned long)were.kills<<2)))*16777619UL)&0xffffffffUL;
    /* the Corprus stages (ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70): none at a fresh start; New Game empties them */
    h=((h^(unsigned long)AW_SpellStoreCorprusCount())*16777619UL)&0xffffffffUL;
    /* the own lists' regenerations (OWN-LIST-REGEN-NOT-ACTING-70): those of the records made so far, as a fresh start */
    h=((h^(unsigned long)AW_SpellStoreRegenCount())*16777619UL)&0xffffffffUL;
    /* the other actors' items' kept charges (ENCHANTING-61): none at a fresh start; New Game empties them */
    h=((h^(unsigned long)AW_ChargeCount())*16777619UL)&0xffffffffUL;
    /* the fight orders on the actors' records (MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68): none at a fresh start */
    return ((h^(unsigned long)(AW_ActorStateReady()?AW_ActorOrderCount():0))*16777619UL)&0xffffffffUL;
}
/* CELL-CHANGES-59 slice 7: the save's hooks for respawn and migration (aw_save.h) */
static int save_other_ok(void){return AW_PlacedRefs()!=NULL;}
static int save_ident_refresh(aw_ledger_t *l){return AW_PlacedIdentRefresh(l);}   /* 0: refused (aw_save.c) */
static long save_migrate(aw_ledger_t *l,void *dropped){return AW_PlacedMigrate(l,dropped);}
/* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76 (v0.0.76, aw_save.h aw_save_actor_ids): a loaded save's actor records, dead
 * counts and levelled picks of another actor table, read by record id (aw_actorstate.h the remap); 1 open, 2 its ids
 * could not be read (no memory), 0 none */
static int console_spell_row(const char *id);
static int actor_ids_state;
static int remap_item_row(void *context,const char *id){(void)context;return console_item_row(id);}
static int remap_spell_row(void *context,const char *id){(void)context;return console_spell_row(id);}
/* OpenMW keeps a saved reference's state only for the reference of the same RefNum AND the same RefId, else drops it
 * (mwworld/cellstore.cpp readReferenceCollection): here a placed reference of this game by its stable key (below the
 * builder's own ranges, tools/ref_identity.py) whose record is the saved base's id; a levelled list's reference holds
 * what its list rolled, so any of its actors */
static int remap_reference_ok(void *context,uint32_t reference,const char *base_id){
    aw_refs_t *r=AW_PlacedRefs();uint32_t record,flags;
    (void)context;
    if(!r || !reference || reference>=0x800000u || !AW_RefsFind(r,reference,&record,&flags))return 0;
    return (flags&AW_REFS_LEVELLED) || record==AW_LedgerNameHash(base_id);
}
static int save_actor_ids(const unsigned char *data,int bytes,int other){
    aw_actor_remap_io_t io;
    aw_ledger_pick_map=NULL;actor_ids_state=0;
    (void)AW_ActorStateRemapEnd(NULL,0);   /* none open from before: a load's remap ends at its spawn */
    if(!AW_MwscriptActors() || !data || bytes<8 || memcmp(data+bytes-4,"AWTR",4) ||
       AW_ActorStateIdsBytes(data,bytes-8)<0)return 0;   /* no ids: as before (a save of other data: dropped) */
    /* the same game data and this table's rows: read as they are */
    if(!other && AW_ActorStateIdsSame(data,bytes-8)!=0)return 0;
    io.item_row=remap_item_row;io.spell_row=remap_spell_row;io.context=NULL;
    /* the same game data has the same references (the same content files): only another's are looked up */
    io.reference_ok=other?remap_reference_ok:NULL;
    if(!AW_ActorStateRemapBegin(data,bytes-8,&io)){actor_ids_state=2;return 1;}
    /* the same game data, and every row the save names the same here (a build whose scripts changed and whose actor
     * table did not): read as they are, the other parts by row (charges, Corprus) kept as before */
    if(!other && AW_ActorStateRemapIdentity()){(void)AW_ActorStateRemapEnd(NULL,0);return 0;}
    actor_ids_state=1;
    if(other)aw_ledger_pick_map=AW_ActorStateRemapPick;   /* the migration maps the list's picks */
    else (void)AW_LedgerPicksMap(&aw_ledger,AW_ActorStateRemapPick);   /* no migration: mapped here */
    return 1;
}
/* at the spawn's end (aw_save.c): the remap closed, its one line; or, without it, every record and dead count dropped */
static int save_drop_actor_records(void){
    unsigned long left;int was=actor_ids_state;
    aw_ledger_pick_map=NULL;actor_ids_state=0;
    if(!AW_ActorStateReady())return 0;
    if(AW_ActorStateRemapOpen()){
        /* the line on the heap for this call (the 68k stack is small; nothing of it stays resident) */
        char *line=(char *)AW_TryMalloc(720);
        left=AW_ActorStateRemapEnd(line,line?720:0);
        if(line){Con_Printf("%s\n",line);free(line);}
        else Con_Printf("Actor records matched by reference and record id: %lu left out.\n",left);
        return (int)left;
    }
    Con_Printf("Saved actor records of another actor table dropped: %s.\n",
               was==2?"no memory to read the ids of its rows":"the save holds no ids of its rows (one made before v0.0.76)");
    return AW_ActorStateDropAll();
}
/* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68: a respawned actor's record goes, and its active effects with it (its
 * always-active spells' too: the respawned actor starts from the game data) */
static int actor_forget(uint32_t reference){
    (void)AW_ChargesForget(reference);   /* ENCHANTING-61: its items come back new, their charges full */
    (void)AW_GoldPoolForget(reference);  /* TRANSACTIONS-AS-ORIGINAL-75: and its record's gold (a new CreatureStats) */
    AW_SpellStoreForget(reference);AW_EffectsForget(reference);return AW_ActorForget(reference);
}
extern uint32_t (*aw_actors_ref_flags)(uint32_t key,aw_ledger_respawn_t *rule);
extern int (*aw_actors_forget)(uint32_t reference);
static void save_notice(const char *line){AW_UISubtitle("",line,8);}
/* ACTOR-DEAD-RESPAWN-INTERIOR-65: the actors' change list asks whether the live record of a placed REFERENCE is dead
 * (a death a script, a spell or a fall gave it without a fight's slot); never creates a record */
extern int (*aw_actor_dead_record)(unsigned reference);
static int actor_dead_record(unsigned reference){
    aw_actor_t *a=AW_ActorStateReady() && reference?AW_ActorGet((uint32_t)reference,AW_ACTOR_NONE,0):NULL;
    return a && (a->flags&AWL_DEAD)?1:0;
}
/* COMBAT-RESUMED-FIGHT-TARGETS-PLAYER-68 (aw_actors.c SpawnOne, ApplyLoaded): the change list's kept fight of E starts
 * again against its order's target. An order against another actor: against that actor when it is here and alive; when
 * it is not, nothing now (the order waits for it, fight_orders), never the player in its place. No order on its record
 * (a fight the actor began on sight, a save from before v0.0.68): against the player, as before. 1 when it fights. */
extern int (*aw_actors_fight_resume)(edict_t *e);
static int fight_resume(edict_t *e){
    uint32_t ref=ref_of_edict(e);edict_t *o;aw_actor_t *b;int ok;
    aw_actor_t *a=ref && AW_MwscriptActors()?AW_ActorGet(ref,AW_ACTOR_NONE,0):NULL;
    /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: the console's word on it */
    AW_CombatEngageCause("a fight kept on the change list, resumed");
    if(!a || !(a->flags&AWL_COMBAT) || !a->fight_ref || a->fight_ref==AW_ACTOR_PLAYER_REF){
        ok=AW_CombatTestEngage(e,0);AW_CombatEngageCause(NULL);return ok;}
    o=edict_of(edict_of_ref(a->fight_ref));
    if(!o || o==e || !is_actor(o) || AW_ActorIsDead(o) || !(b=record_of_edict(o)) || (b->flags&AWL_DEAD)){
        AW_CombatEngageCause(NULL);return 0;}
    ok=fight_start(a,e,o,b);AW_CombatEngageCause(NULL);
    return ok;
}
/* ESSENTIAL-DEATH-MESSAGE-66: an actor record's death (any cause) of an essential character shows the game's box */
static void actor_killed(const aw_actor_t *a){
    /* ENCHANTING-61: a creature dying under the player's Soultrap fills his smallest empty gem that holds its soul
     * (OpenMW 0.53 actors.cpp 1831-1833, at the death beside the essential box; aw_soulgem.c), its sound where it died */
    if(a && a->kind==1 && a->reference!=AW_ACTOR_PLAYER_REF && AW_EffectsHasOn(a->reference,AW_EFFECT_SOULTRAP)){
        edict_t *e=fx_edict(a->reference);
        if(!e)e=edict_of(edict_of_ref(a->reference));
        if(AW_SoulGemTrap(a,e && !e->free?e->v.origin:NULL))AW_MwvmStateChanged();
    }
    if(a && (a->record_flags&AWR_ESSENTIAL) && a->reference!=AW_ACTOR_PLAYER_REF)
        AW_CombatEssentialKilled((unsigned long)a->reference,NULL);
}
static uint32_t actors_ref_flags(uint32_t key,aw_ledger_respawn_t *rule){
    aw_refs_t *r=AW_PlacedRefs();
    if(r && rule)*rule=r->respawn;
    return AW_PlacedRefFlags(key);
}
static int crime_witness(edict_t *e,aw_crime_witness_t *w);
static int crime_attack(edict_t *e,int fight);
static void crime_thief(aw_crime_thief_t *t);
static void crime_disposition(edict_t *e,int change,int permanent);
static void crime_calm(edict_t *e);
static int crime_guard(edict_t *e);
static int crime_greet(edict_t *e);
/* DIALOGUE-AGGRO-62 (quakedef.h aw_ambient_fight_now): the Fight of E's live record (a SetFight or ModFight of a script
 * or an answer lands there), -1 when it has none or is dead; never a search of the actor table on disk */
static int ambient_fight_now(edict_t *e){
    eval_t *r=e && e!=sv_player?field_ref(e):NULL;aw_actor_t *a;int mod[2];
    a=r && r->_float>0?AW_ActorGet((uint32_t)r->_float,AW_ACTOR_NONE,0):NULL;
    if(!a || (a->flags&AWL_DEAD))return -1;
    /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72: the Fight the actor reads (getFightTerm: with Frenzy and Calm, at least 0); 0 under
     * its own kind's Calm, which is never aggressive (isAggressionCapable) */
    if(ai_effects_of(a,mod)&AW_AI_FX_CALM)return 0;
    return AW_CombatAiSetting((int)AW_ActorStat(a,AWA_FIGHT),mod[0],1);
}
/* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68 (aw_glut.h THE LIVE HELLO): the Hello of E's changed record (a SetHello or
 * ModHello lands there, a loaded save's records are changed ones), -1 when it has none: its placement's distance is
 * the game data's. Never a search of the actor table on disk, nothing made. */
static int record_hello(edict_t *e){
    eval_t *r=e && e!=sv_player?field_ref(e):NULL;aw_actor_t *a;
    a=r && r->_float>0?AW_ActorGet((uint32_t)r->_float,AW_ACTOR_NONE,0):NULL;
    return a && (a->flags&AWL_CHANGED)?(int)a->hello:-1;
}
/* at spawn (aw_glut.c AW_GlutPrep): while a save is loading, the pool still holds the records of the game before it,
 * and the save's come after the place's spawn: then loaded_hello, for each actor, once they are in (aw_save.c) */
static int spawn_hello(edict_t *e){return AW_SaveLoadPending()?-1:record_hello(e);}
static void loaded_hello(edict_t *e){int h=record_hello(e);if(h>=0)AW_GlutHelloSet(e,h);}
static int trap_cast(const char *spell);
/* HEART-SWINGS-AFTER-DAGOTH-DEAD-72 (host_combat's combat_cause): the script whose StartCombat orders the fight of A,
 * the reference it runs on (0: a global script) and A's own, for the combat layer's console line of the move into
 * combat (LorkhanHeart on the Heart's reference orders dagoth_ur_2's fight) */
static void script_cause(int instance,const aw_actor_t *a){
    aw_mwvm_instance_t *in=instance>=0?AW_MwvmInstance(instance):NULL;char name[40],why[128];int s;
    /* no line to say it on: no name read (the console's readout, or dbg events attack: PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74) */
    if(!aw_event_attack && !Cvar_VariableValue("aw_combat_readout"))return;
    if(!in || (s=AW_MwvmScriptName(in->script))<0 || !read_string(s,name,sizeof(name)))strcpy(name,"a script");
    sprintf(why,"script %.39s's StartCombat (run on ref %lu, the actor ref %lu)",name,in?(unsigned long)in->reference:0UL,
            a?(unsigned long)a->reference:0UL);
    AW_CombatEngageCause(why);
}
extern void (*aw_inventory_light_out_sound)(void);   /* aw_inventory.c; not in aw_inventory.h (PLAYER-LIGHT-WATER-SOUND-73) */
static void light_out_sound(void);
static int ui_sound(const char *id);
static void hands_item_sound(int up);
static int preset_spells(const unsigned char *data,int bytes){
    if(!AW_MwscriptActors() || !AW_ActorPresetSpells(data,bytes,console_spell_row))return 0;
    applied_race=applied_birth=applied_class=-2;applied_n=0;creation_generation++;
    return 1;
}
void AW_MwscriptInit(void){
    aw_preset_spells=preset_spells;
    Cvar_RegisterVariable(&mwscript);Cvar_RegisterVariable(&aw_fx_bound);
    aw_inventory_light_out_sound=light_out_sound;   /* "torch out" in the water (PLAYER-LIGHT-WATER-SOUND-73) */
    aw_worldui_sound=ui_sound;   /* the inventory window's item and button sounds (DBG-WINDOW-TARGETS-73) */
    aw_hands_item_sound=hands_item_sound;   /* a weapon, lockpick or probe readied or put away (PICKPROBE-HELD-MODEL-70) */
    aw_combat_wolf_sound=wolf_sound;        /* the werewolf's WolfSwing and WolfHit (WEREWOLF-PLAYER-NO-ATTACK-73) */
    stats_hooks();
    aw_actors_ref_flags=actors_ref_flags;aw_actors_forget=actor_forget;aw_save_notice=save_notice;
    /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (aw_spellstore.h): a record's own list acts on it from its spawn, Corprus
     * keeps the game clock, a Sun Damage lands by the sun */
    aw_actor_made=AW_SpellStoreSpawn;aw_spellstore_clock=game_minutes;aw_effects_sun=sun_share_now;
    /* an Absorb's caster gains what its target loses (MAGIC-ABSORB-CASTER-GAINS-NOTHING-72) */
    aw_effects_caster=absorb_caster;aw_effects_caster_done=absorb_caster_done;
    aw_effects_wear=effect_wear;   /* a Disintegrate wears its owner's gear (SPELL-EFFECTS-57) */
    aw_ambient_commander=command_holder;   /* who commands an actor now (SPELL-EFFECTS-57, aw_ambient.c "Command") */
    aw_companion_despawn=spawn_remove;aw_companion_placeholder=placeholder_edict;   /* dbg despawn (DBG-SPAWN-MENU-67) */
    /* Companion Share (DIALOGUE-COMPANION-SHARE-MISSING-68): the strip's companion side */
    aw_cstrip_share.items=share_items;aw_cstrip_share.move=share_move;aw_cstrip_share.profit=share_profit;
    aw_cstrip_share.load=share_load;aw_cstrip_share.here=share_here;
    aw_cstrip_share.disposable=share_disposable;aw_cstrip_share.dispose=share_dispose;   /* CORPSE-DISPOSE-MISSING-65 */
    aw_actor_dead_record=actor_dead_record;
    aw_mwvm_clock=Sys_FloatTime;   /* MWSCRIPT-TICK-SHARE-66 */
    aw_save_other_ok=save_other_ok;aw_save_ident_refresh=save_ident_refresh;aw_save_migrate=save_migrate;
    aw_save_drop_actor_records=save_drop_actor_records;aw_save_actor_ids=save_actor_ids;
    aw_save_new_game=new_game_hook;   /* the original's run-once new-game scripts (NPC-STORY-DISABLED-AT-START-42) */
    AW_FallInit();                    /* held and falling actors (SCRIPTED-EVENT-FALLING-MAGE-61) */
    AW_WaterInit();                   /* the rooms' water planes (MWSCRIPT-WATER-LEVEL-STATIC-67) */
    AW_ObjPoseInit();                 /* the end poses of the scripts' groups on objects (MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68) */
    aw_worldui_equip_script=equip_script;   /* OnPCEquip and PCSkipEquip (MWSCRIPT-GAP-FUNCTIONS-62) */
    aw_inventory_slot_left=slot_left;       /* OnPCEquip 0 on every route off a slot (SCRIPTED-ITEMS-IN-PLAY-70) */
    aw_inventory_equip_script=equip_script;   /* and the console's equip / unequip (MWSCRIPT-UNPLACED-RECORD-SCRIPTS-61) */
    AW_StandingReset();AW_EffectsReset();
    aw_save_actors_export=actors_export;aw_save_actors_import=actors_import;   /* the actor record (feature 16) */
    aw_save_busy=save_busy;   /* SAVE-INSIDE-SCRIPT-STEP-66: no save inside a script step */
    aw_save_busy_clear=save_busy_clear;   /* SAVE-AUTOSAVE-REGRESSED-67: a step an error ended does not hold saves */
    aw_save_explored_encode=explored_encode;aw_save_explored_import=explored_import;   /* the explored map (4096) */
    aw_save_objects_export=objects_export;aw_save_objects_import=objects_import;
    aw_save_script_export=script_export;aw_save_script_import=script_import;   /* CELL-CHANGES-59 slice 4 */
    aw_state_fact_get=fact_get;aw_state_fact_set=fact_set;   /* named globals past 32: the list's facts (slice 4) */
    aw_object_lock_level=AW_ObjectLockLevel;   /* the doors read a script's Lock and Unlock */
    aw_object_lock=AW_ObjectLock;aw_door_open=door_open;   /* CELL-CHANGES-59 slice 2: the key's unlock, door poses */
    aw_scene_intercept=aw_hinged_intercept=object_intercept;
    aw_trap_cast=trap_cast;   /* a sprung trap's spell on the player (TRAPS-WHEN-OPENED-63) */
    /* TELEKINESIS-EFFECT-73: a door used at range glows in the effect's colour (aw_scene.c load doors, aw_hinged_door.c) */
    {extern int (*aw_scene_glow)(const float mins[3],const float maxs[3],int mgef,float seconds);
     extern int (*aw_door_glow)(const float mins[3],const float maxs[3],int mgef,float seconds);
     aw_scene_glow=aw_door_glow=AW_MagicGlow;}
    aw_item_added=item_added;   /* OnPCAdd (CENSUS-INTRO-SCRIPTS-62) */
    aw_worldui_werewolf=were_form;   /* the inventory and magic windows refused while a werewolf (WEREWOLF-BODY-63) */
    aw_worldui_detected=AW_DetectMarks;   /* Detect Animal's, Key's, Enchantment's marks (NIGHT-EYE-DETECT-NO-EFFECT-71) */
    aw_worldui_part=map_part;   /* the map's plan draws a classic room's parts where they stand (INTERIOR-MAP-SPLIT-INTO-GRID-75) */
    aw_cast_detect_report=AW_DetectReport;
    aw_cast_bound_report=bound_actors_report;   /* the other actors' bound items (MAGIC-BOUND-ITEMS-NOT-GIVEN-72) */
    aw_items_werewolf=AW_MwscriptWerewolfNpc;   /* a turned NPC holds nothing (NPC-WEREWOLF-NO-MODEL-66) */
    aw_items_held=items_held;   /* an actor holds what its own record has equipped (ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69) */
    aw_items_light=items_light;aw_items_light_out=items_light_out;   /* and its own light (NPC-CARRIED-LIGHTS-ONLY-GUARDS-69) */
    /* v0.0.72: while its record has them (ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69), and a body keeps what it died
     * holding (CORPSE-WEAPON-GONE-AFTER-FIGHT-69) */
    aw_items_held_rows=items_held_rows;aw_actor_item_changed=actor_item_changed;aw_actor_werewolf=werewolf_ref;
    aw_combat_died_armed=died_armed;aw_combat_lay_armed=lay_armed;
    aw_npc_body_ref=npc_body_ref;aw_npc_body_taken=npc_body_taken;   /* method 2 of the body (NPC-PARTS-RUNTIME-59) */
    aw_combat_werewolf=AW_MwscriptWerewolfNpc;  /* and fights with its claws only (NPC-WEREWOLF-FIGHTS-ARMED-68) */
    aw_talk_werewolf=AW_MwscriptWerewolfNpc;    /* and is not talked to by the use key (NPC-WEREWOLF-TALK-OFFERED-68) */
    aw_talk_player_werewolf=player_is_werewolf; /* nor does a werewolf player use any actor */
    aw_combat_claw_mult=were_claw_mult;         /* the claws' multiplier now: the global WerewolfClawMult */
    aw_combat_known_werewolf=pc_known_werewolf; /* people attack a known werewolf on sight (WEREWOLF-FORM-NO-REACTION-71) */
    aw_view_were_race=actor_race;               /* drawn at its race's size (WEREWOLF-RACE-SCALE-68) */
    aw_item_removed=item_removed;   /* a carried item's script stops with the last one (MWSCRIPT-UNPLACED-ATTACH-62) */
    aw_actors_levelled_spawned=levelled_spawned;   /* a levelled pick runs its record's script (the same item) */
    aw_rest_spawn=rest_creature;   /* a wilderness rest cut short brings its creature (REST-CUT-NO-CREATURE-67) */
    aw_rest_debug_scripts=sleep_report;   /* dbg rest / dbg wait: the sleep scripts' outcome (DBG-REST-73) */
    aw_opening_activate=object_intercept;      /* census type amiwind: the clerk starts his talk (OPENING-REGRESSION-64) */
    aw_opening_disable=opening_disable;        /* the ship's guards and props go by Disable (OPENING-SHIP-DOCK-SCRIPTS-HAND-ACTED-69) */
    aw_inventory_intercept=object_intercept;   /* OnActivate takes a placed item's use */   /* OnActivate takes a door's use */
    aw_inventory_takes_use=object_takes_use;   /* a named activator whose script reads OnActivate is used (ROOM-SCRIPTED-ACTIVATOR-NO-USE-68) */
    aw_actor_disabled=AW_ObjectDisabled;   /* the CHIM window spawns no disabled actor */
    aw_scene_door_disabled=AW_ObjectDisabled;   /* nor is a disabled load door used (DOOR-LOAD-DISABLED-STILL-USED-68) */
    aw_actor_killed=actor_killed;          /* an essential character's death box, whatever killed it (ESSENTIAL-DEATH-MESSAGE-66) */
    AW_SoulGemSetup();                     /* ENCHANTING-61: the soul gems' hooks (aw_soulgem.c) */
    aw_actors_visitors=room_visitors;      /* PositionCell: a room spawns the actors moved into it (v0.0.62) */
    aw_scene_followers=followers;          /* the player's followers through a door (v0.0.62) */
    aw_static_flame_gone=AW_ObjectDisabled;   /* a taken candle's flame goes with it (TAKEN-LIGHT-FLAME-STAYS-60) */
    aw_lamp_gone=AW_ObjectDisabled;           /* and outdoors its night lamp light (TAKEN-LIGHT-FLAME-61) */
    aw_arealoop_gone=AW_ObjectDisabled;       /* and its crackle; a disabled object's loop (SOUND-MARKERS-58) */
    aw_inventory_made_item=AW_MadeItemAt;   /* enchanted items (aw_made_N) read through the inventory */
#ifdef AW_COMBAT_EFFECT_MAGNITUDE
    aw_combat_effect_magnitude=effect_magnitude_of;   /* RESIST-NORMAL-WEAPONS-61: the blow's resistance (v0.0.61-weapons) */
    {extern int (*aw_crime_vampire)(struct edict_s *e);aw_crime_vampire=crime_vampire;}   /* SPELL-EFFECTS-57: a vampire */
#endif
    Cmd_AddCommand("aw_mwscript_status",status);
    Cmd_AddCommand("aw_dbattack",dbattack_command);   /* dbg dbattack (DBG-DBATTACK-67) */
    Cmd_AddCommand("aw_mw_target",mw_target);   /* MW-CONSOLE-COMMANDS-62: the console target finder (dbg mw target) */
    /* STEAL-WITNESSED-NO-CRIME-61: the crime rules read the witnesses and the player here */
    aw_crime_witness=crime_witness;aw_crime_attack=crime_attack;aw_crime_thief=crime_thief;
    /* CRIME-59: the other crimes, the arrest and the fine */
    aw_crime_disposition=crime_disposition;aw_crime_calm=crime_calm;aw_crime_greet=crime_greet;aw_crime_guard=crime_guard;
    /* StopCombat and the crime's calm end an actor's fight (MWSCRIPT-STOPCOMBAT-UNWIRED-62: the hook was never set,
     * so StopCombat and a paid fine left the fight going) */
    if(!aw_mwscript_combat_end)aw_mwscript_combat_end=AW_CombatActorEnd;
    aw_combat_calmed=orders_calmed;     /* DBG-COMBAT-CALM-LEAVES-HOSTILE-MARK-68 */
    combat_cause=script_cause;          /* a StartCombat's script on the console (HEART-SWINGS-AFTER-DAGOTH-DEAD-72) */
    aw_combat_pc_hit=pc_hit;            /* OnPCHitMe (MWSCRIPT-ONPCHITME-NEVER-SET-68) */
    /* SUMMONED-CREATURES-62: the hit attempts the summons take their summoners' foes by, the friendly hits */
    aw_combat_hit_attempt=summon_hit_attempt;aw_combat_friendly_blow=summon_friendly_blow;
    aw_actors_fight_resume=fight_resume;   /* COMBAT-RESUMED-FIGHT-TARGETS-PLAYER-68 */
    aw_combat_attacked=attacked_hook;   /* GetAttacked (MWSCRIPT-GAPS-63) */
    aw_combat_bystander_sheet=fight_sheet;aw_combat_bystander_hurt=actor_world_hurt;   /* SHOT-STRAY-ACTOR-NO-DAMAGE-70 */
    aw_combat_sheet_load=AW_ActorSheetLoad;aw_combat_sheet_store=AW_ActorSheetStore;   /* ACTOR-HEALTH-STATES-74 */
    aw_combat_sheet_why=AW_ActorSheetWhy;   /* the stores' reasons, for dbg actorstate trace */
    aw_combat_saved_death=saved_death;      /* MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76 */
    aw_combat_keep_round=keep_round;          /* the player's round a struck actor keeps (PLAYER-SHOT-ROUND-NOT-KEPT-70) */
    aw_combat_armour_class=armour_class_of;   /* a creature's shield's class (CREATURE-SHIELD-NEVER-BLOCKS-69) */
    aw_combat_armour_value=armour_value_of;   /* the bound armour on a fighter's sheet (MAGIC-BOUND-ITEMS-NOT-GIVEN-72) */
    aw_combat_weapon_flags=weapon_flags_of;   /* an actor's silver or magical weapon (ACTOR-WEAPON-ALWAYS-ORDINARY-69) */
    aw_combat_item_broke=item_broke;          /* a shield broken on its arm (ACTOR-BROKEN-WEAPON-STAYS-DRAWN-69) */
    aw_combat_noticed=combat_noticed;        /* the opening blow's awareness (COMBAT-OPENING-BLOW-ALWAYS-CRITICAL-69) */
    aw_combat_player_kill=were_kill_hook;   /* GetWerewolfKills (MWSCRIPT-GAPS-63) */
    aw_combat_weapon_hit=weapon_hit;   /* HitOnMe: the last weapon per victim (MWSCRIPT-INVENTORY-HITONME-62) */
    aw_ambient_fight_now=ambient_fight_now;   /* DIALOGUE-AGGRO-62: a bystander's raised Fight counts */
    /* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: an actor greets from its Hello as a script left it, at spawn and after a load */
    aw_glut_live_hello=spawn_hello;aw_save_actor_loaded=loaded_hello;
    aw_ambient_script_local=ambient_script_local;   /* a follower's stayoutside at a door (read only) */
    aw_combat_ai_effects=ai_effects_edict;    /* Calm, Frenzy, Demoralize, Rally, Turn Undead (MAGIC-FIGHT-FLEE-EFFECTS-NONE-72) */
    aw_combat_disease_contact=disease_contact;   /* a blow passes its diseases on (COMBAT-BLOW-PASSES-NO-DISEASE-69) */
    AW_CrimeInit();
}
/* the speaker of a conversation attacks when its Fight rating with the conversation's disposition reaches 100 */
int AW_MwscriptSpeakerAggro(edict_t *e,int disposition){
    eval_t *v,*r;aw_actor_t *a;aw_fighter_t sheet;int got;
    if(!e || e==sv_player || !(v=field_source(e)) || !v->string)return -1;
    r=field_ref(e);
    if(!(a=speaker_actor(pr_strings+v->string,r?(unsigned long)r->_float:0)) || (a->flags&AWL_DEAD))return -1;
    if(AW_CombatFighter(e))return 0;              /* fighting already (an answer's StartCombat) */
    if(!AW_CombatActorLoad(pr_strings+v->string,&sheet))return -1;
    to_fighter(a,&sheet);
    /* DIALOGUE-AGGRO-62: the Fight the actor has now (an answer's SetFight, a persuasion's change), not the sheet's */
    /* MAGIC-FIGHT-FLEE-EFFECTS-NONE-72: with the Frenzy and Calm on it now (a Calm itself: AW_CombatAggro refuses) */
    {int mod[2],f;ai_effects_of(a,mod);f=AW_CombatAiSetting((int)AW_ActorStat(a,AWA_FIGHT),mod[0],1);
     sheet.fight=(unsigned char)(f>100?100:f);}
    AW_CombatEngageCause("its conversation");   /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: the console's word on it */
    if((got=AW_CombatAggro(e,&sheet,NULL,disposition,NULL,NULL))>0){order_set(a,AW_ACTOR_PLAYER_REF);combat_starts++;}
    AW_CombatEngageCause(NULL);
    return got;
}
/* STEAL-WITNESSED-NO-CRIME-61 (aw_crime.h): what the crime rules read of NPC E and of the player, and a witness's
 * attack; from the actor records in memory (the area's stat blocks), the effects and the player's sheet */
static float fatigue_term_of(float current,float maximum){
    float normalised=maximum<1?1:current/maximum;
    if(normalised<0)normalised=0;
    if(!AW_CombatSettingsLoad())return 1;
    return aw_combat_settings.fFatigueBase-aw_combat_settings.fFatigueMult*(1-normalised);   /* getFatigueTerm */
}
/* isClass(actor, "guard"): the class string read once per class (a few classes in an area), then kept by its string
 * number (16 rows) */
static int guard_class(int clas){
    static struct {int clas,guard;} known[16];static int nknown;int i;char name[32];
    if(clas==AW_ACTOR_NONE)return 0;
    for(i=0;i<nknown;i++)if(known[i].clas==clas)return known[i].guard;
    i=read_string(clas,name,sizeof(name)) && !Q_strcasecmp(name,"guard");
    if(nknown<16){known[nknown].clas=clas;known[nknown].guard=i;nknown++;}
    return i;
}
static aw_actor_t *crime_actor(edict_t *e){
    eval_t *v,*r;aw_actor_t *a;
    if(!e || e==sv_player || !(v=field_source(e)) || !v->string)return NULL;
    r=field_ref(e);
    /* the live record by its reference alone (the area load made it from the area's stat block): no search of the
     * actor table on disk; s12: the first theft's seven searches and class reads took 650 ms. The search only for a
     * record not made yet. */
    a=r && r->_float>0?AW_ActorGet((uint32_t)r->_float,AW_ACTOR_NONE,0):NULL;
    if(!a)a=speaker_actor(pr_strings+v->string,r?(unsigned long)r->_float:0);
    return a && a->kind==0?a:NULL;   /* NPCs only */
}
static int crime_witness(edict_t *e,aw_crime_witness_t *w){
    aw_actor_t *a;aw_actor_base_t b;const aw_fighter_t *f;int want=w->want_faction;vec3_t d;
    memset(w,0,sizeof(*w));
    if(!(a=crime_actor(e)))return 0;
    f=AW_CombatFighter(e);
    w->can_report=!(a->flags&AWL_DEAD) && !AW_ActorIsDead(e) && !(f && (f->dead || f->knocked));   /* canReportCrime */
    w->engaged=f && !f->dead;
    w->alarm=(int)AW_ActorStat(a,AWA_ALARM);w->fight=(int)AW_ActorStat(a,AWA_FIGHT);
    w->disposition=(int)AW_ActorStat(disposition_restore(a),AWA_DISPOSITION);
    w->reference=a->reference;
    if(AW_ActorBase(a->base,&b)){
        w->guard=guard_class(b.clas);
        if(want && b.faction!=AW_ACTOR_NONE && !read_string(b.faction,w->faction,sizeof(w->faction)))w->faction[0]=0;
    }
    /* isAggressive: its Fight with the disposition and distance biases at 100, or fighting already; against a werewolf
     * player or one known as a werewolf it adds iWerewolfFightMod (combat.cpp 632-646, WEREWOLF-FORM-NO-REACTION-71) */
    if(sv_player && AW_CombatAiLoaded()){
        VectorSubtract(e->v.origin,sv_player->v.origin,d);
        w->aggressive=w->engaged || AW_CombatFightRating(&aw_combat_ai,w->fight,w->disposition+AW_CrimeDispositionOf(a->reference),
                                                         (float)Length(d)/AW_MOVE_UNIT_SCALE)+AW_CombatWerewolfFightAdd(1)>=100;
    }
    w->observer.sneak=AW_ActorStat(a,AWA_SKILL+19);w->observer.agility=AW_ActorStat(a,AWA_ATTRIBUTE+3);
    w->observer.luck=AW_ActorStat(a,AWA_ATTRIBUTE+7);
    w->observer.blind=a->reference?AW_EffectsMagnitude(a->reference,47,AW_EFFECT_NO_ARG):0;   /* Blind */
    w->observer.fatigue_term=fatigue_term_of(a->dyn_cur[2],a->dyn_base[2]);
    return 1;
}
/* CRIME-59: the crime rules' other acts on an NPC: a disposition change for good (a victim's: its base), the calm after
 * a fine (its fight ends, its Fight back to its record's), the guard's arrest talk, its class */
static void crime_disposition(edict_t *e,int change,int permanent){
    aw_actor_t *a=crime_actor(e);
    if(!a || !permanent)return;
    AW_ActorModStat(disposition_restore(a),AWA_DISPOSITION,(float)change);disposition_keep(a);AW_MwvmStateChanged();
}
static void crime_calm(edict_t *e){
    aw_actor_t *a=crime_actor(e);aw_actor_base_t b;
    if(AW_CombatFighter(e) && aw_mwscript_combat_end){aw_mwscript_combat_end(e);combat_stops++;}
    if(!a)return;
    AW_ActorOrder(a,0);
    if(AW_ActorBase(a->base,&b))AW_ActorSetStat(a,AWA_FIGHT,(float)b.fight);   /* getBaseFightRating */
    AW_MwvmStateChanged();
}
/* AiPursue's arrest (OpenMW 0.51 aipursue.cpp: pushGuiMode(GM_Dialogue, actor) once near and in sight, whatever the
 * talk prompt's rules): the greeting as a talk would play it; when the general talk rule refuses the actor (an
 * opening-scene role: the census office's guards, STEAL-WITNESSED-NO-CRIME-61) the conversation opens directly, its
 * greeting picked from the dialogue table with the live conditions (Alarmed, CharGenState). Not a dead or fighting one. */
static int crime_greet(edict_t *e){
    aw_actor_t *a=crime_actor(e);const aw_fighter_t *f=e?AW_CombatFighter(e):NULL;
    if(force_greeting(e))return 1;
    if(!a || (a->flags&AWL_DEAD) || f || AW_DialWindowActive())return 0;
    if(!AW_DialWindowOpen(e,"",0))return 0;
    greetings++;return 1;
}
static int crime_guard(edict_t *e){
    aw_actor_t *a=crime_actor(e);aw_actor_base_t b;
    return a && AW_ActorBase(a->base,&b) && guard_class(b.clas);
}
/* a global by name set to VALUE (updateDialogueGlobals); 0 when the file has no such global */
static int crime_set_global(const char *name,int value){
    int g,type=0;aw_mwcell_t c;
    if(!AW_MwvmLoaded())return 0;
    global_names_load();
    for(g=0;global_names && global_offsets && g<global_count;g++)
        if(global_offsets[g]>=0 && same_id(global_names+global_offsets[g],name)){
            AW_MwvmGlobalName(g,&type);
            if(type==2)c.f=(float)value;else c.i=value;
            if(AW_MwvmGlobalBits(g)!=(uint32_t)c.i)AW_MwvmGlobalSetBits(g,(uint32_t)c.i);
            return 1;
        }
    return 0;
}
static int crime_attack(edict_t *e,int fight){
    eval_t *v,*r;aw_actor_t *a;aw_fighter_t sheet;
    if(!e || e==sv_player || !sv_player || sv_player->v.health<=0 || !(v=field_source(e)) || !v->string)return 0;
    r=field_ref(e);
    a=r && r->_float>0?AW_ActorGet((uint32_t)r->_float,AW_ACTOR_NONE,0):NULL;   /* as crime_witness */
    if(!a)a=speaker_actor(pr_strings+v->string,r?(unsigned long)r->_float:0);
    if(!a || (a->flags&AWL_DEAD))return 0;
    AW_ActorSetStat(a,AWA_FIGHT,(float)(fight>100?100:fight));   /* the Fight kept: it fights on after a Calm (OpenMW) */
    if(AW_CombatFighter(e))return 1;                              /* already fighting */
    /* every fight slot taken: no sheet read from disk for a fight that cannot start (s4: two of the six reads of
     * combat/actors.txt at a theft were for such witnesses). The slots themselves are asked
     * (MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68; a literal 4 against the player's hostiles before, which missed the slots
     * held by fights between two actors) */
    {int AW_CombatSlotsFree(void);   /* aw_combat.c; declared here: aw_combat.h is keyed by the CHIM world stage */
     if(AW_CombatSlotsFree()<=0)return 0;}
    if(!AW_CombatActorLoad(pr_strings+v->string,&sheet))return 0;
    to_fighter(a,&sheet);sheet.fight=(unsigned char)(fight>100?100:fight);sheet.aware=1;
    AW_CombatEngageCause("a crime it saw or suffered");   /* HEART-SWINGS-AFTER-DAGOTH-DEAD-72: the console's word on it */
    if(!AW_CombatEngage(e,&sheet,NULL))return 0;
    order_set(a,AW_ACTOR_PLAYER_REF);combat_starts++;
    return 1;
}
static void crime_thief(aw_crime_thief_t *t){
    aw_actor_t *p=player_record();aw_inventory_item_t boots;float maximum=0,fatigue=AW_CombatPlayerFatigue(&maximum);
    t->sneaking=AW_MoveSneaking();
    if(p){t->sneak=AW_ActorStat(p,AWA_SKILL+19);t->agility=AW_ActorStat(p,AWA_ATTRIBUTE+3);t->luck=AW_ActorStat(p,AWA_ATTRIBUTE+7);}
    t->boot_weight=sv_player && ((int)sv_player->v.flags&FL_ONGROUND) && AW_InventoryEquippedItem(AW_SLOT_BOOTS,&boots)?
                   boots.weight:0;
    t->fatigue_term=fatigue_term_of(fatigue,maximum);
    t->chameleon=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,40,AW_EFFECT_NO_ARG);       /* Chameleon */
    t->invisibility=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,39,AW_EFFECT_NO_ARG);    /* Invisibility */
}
int AW_MwscriptActorRow(const char *record){
    int row;
    return AW_MwscriptActors() && record && (row=AW_ActorFind(record))>=0?row:-1;
}
/* the engage tick's part: memory only (the actor pool, the player's standing) */
void AW_MwscriptDispositionNow(int actor_row,unsigned long reference,int base,aw_dial_facts_t *f){
    aw_actor_t *a;
    f->base=base;f->rank=standing_rank;f->bounty=AW_StandingCrime();
    f->personality=aw_character.valid?player_attribute(6):50.0f;   /* modified (DISPOSITION-PRICES-BASE-PERSONALITY-75) */
    f->diseased=disposition_diseased(0);f->weapon_drawn=disposition_weapon_drawn();f->charm=disposition_charm(reference);
    if(reference && actor_row>=0 && AW_MwscriptActors() && (a=AW_ActorGet((uint32_t)reference,actor_row,0))!=NULL)
        f->base=(int)AW_ActorStat(disposition_restore(a),AWA_DISPOSITION);
    else f->base=disposition_kept(reference,f->base);
    f->base+=AW_CrimeDispositionOf(reference);   /* CRIME-59: the crime's temporary change */
}
/* Training (DIALOGUE-COMPLETE-58): the speaker's skills (its actor record), the player's skill (raised by one when
 * RAISE, at most 100) and attribute */
int AW_MwscriptNpcSkills(const char *record,unsigned long reference,float *out){
    aw_actor_t *a=speaker_actor(record,reference);int i;
    for(i=0;i<27;i++)out[i]=a?AW_ActorStat(a,AWA_SKILL+i):0;
    return a!=NULL;
}
int AW_MwscriptPlayerSkill(int which,int raise){
    if(!aw_character.valid || which<0 || which>=27)return 0;
    /* MAGIC-STAT-EFFECTS-IN-RULES-72: the cap is the base's (a Fortify Skill does not stop it) */
    if(raise && AW_CHARACTER_SKILL_BASE(&aw_character,which)<100){aw_character.skills[which]++;AW_MwvmStateChanged();}
    return aw_character.skills[which];
}
/* MAGIC-STAT-EFFECTS-IN-RULES-72: the player's BASE skill (OpenMW getBase: the training price and its two checks,
 * trainingwindow.cpp 119, 172, 180, 187), the effects' share left out */
int AW_MwscriptPlayerSkillBase(int which){
    if(!aw_character.valid || which<0 || which>=27)return 0;
    (void)player_record();   /* the share worked out again first after a load (no change to the sheet) */
    return AW_CHARACTER_SKILL_BASE(&aw_character,which);
}
/* MAGIC-STAT-EFFECTS-IN-RULES-72: the player's MODIFIED attribute (a Fortify, a Drain or Damage, a birthsign's ability
 * counted, not below 0), as OpenMW trainingwindow.cpp 187 reads the governing attribute a skill may not be trained past
 * (getModified); before, the base */
int AW_MwscriptPlayerAttribute(int attribute){
    return aw_character.valid && attribute>=0 && attribute<8?(int)player_attribute(attribute):0;
}
/* Spells for sale (DIALOGUE-COMPLETE-58; OpenMW SpellBuyingWindow): the speaker's spells of the plain spell type the
 * player does not know yet, sorted by name (any case); their names and costs; buying one adds it to the player */
int AW_MwscriptSpellsForSale(const char *record,unsigned long reference,int *out,int max,char (*names)[48],int *costs){
    aw_actor_t *a=speaker_actor(record,reference),*p=player_record();int held[64],n,i,j,k=0,type;
    if(!a || !p)return 0;
    n=AW_ActorSpells(a,held,64);
    for(i=0;i<n && k<max;i++){
        char name[48];int cost;
        if(!AW_ActorSpellInfo(held[i],&type,name,sizeof(name),&cost) || type!=0 || AW_ActorHasSpell(p,held[i]))continue;
        for(j=k;j>0 && Q_strcasecmp(names[j-1],name)>0;j--){out[j]=out[j-1];costs[j]=costs[j-1];memcpy(names[j],names[j-1],48);}
        out[j]=held[i];costs[j]=cost;memcpy(names[j],name,48);k++;
    }
    return k;
}
int AW_MwscriptBuySpell(int spell){
    aw_actor_t *p=player_record();
    return p && AW_ActorAddSpell(p,spell);
}
/* AUTODIAL-NO-SERVICE-ROW-STEP-76 (aw_dial.h): whether the player knows SPELL, as the Spells page leaves out the spells
 * he knows (OpenMW 0.53 spellbuyingwindow.cpp 129 playerHasSpell) and a sale adds it (188); read only, for dbg
 * autodialogue's verdict on a spell bought */
int AW_MwscriptPlayerKnowsSpell(int spell){
    aw_actor_t *p=player_record();
    return p?AW_ActorHasSpell(p,spell)!=0:-1;
}
static int ware_of(const char *id,aw_dial_ware_t *w){
    aw_inventory_item_t it;
    if(!AW_InventoryRead(id,&it))return 0;
    Q_snprintf(w->id,sizeof(w->id),"%s",id);Q_snprintf(w->name,sizeof(w->name),"%s",it.name[0]?it.name:id);
    w->value=it.value;w->category=it.category;w->enchanted=it.enchantment[0]!=0;
    return 1;
}
/* the merchant's stock: what its record holds now, equipped things and gold aside (OpenMW trades neither). The copies
 * it wears are aside, its spare copies offered (MWSCRIPT-ADDITEM-NO-EQUIP-68, v0.0.74: AW_ActorItems marks the worn
 * copies; OpenMW 0.53 mwgui/tradeitemmodel.cpp update 197-203 leaves out the worn stack, the original parts a worn copy
 * from the rest; before, a thing it wore one of was not offered at all) */
int AW_MwscriptStock(const char *record,unsigned long reference,aw_dial_ware_t *out,int max){
    aw_actor_t *a=speaker_actor(record,reference);int *items,n,i,j,k=0;char id[40];aw_owned_ware_t *place;
    if(!a || max<1)return 0;
    /* BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: as many of its rows as the page holds (64 before, so a bookseller's
     * longer list was cut off: Jobasha's wares are 68 kinds); the three lists from the heap, not the 68k stack */
    if(!(items=(int *)AW_TryMalloc(sizeof(int)*3*(size_t)max)))return 0;
    n=AW_ActorItems(a,items,items+max,items+2*max,max);
    for(i=0;i<n && k<max;i++){
        if(items[max+i]-items[2*max+i]<=0 || !AW_ActorItemId(items[i],id,sizeof(id)) || !ware_of(id,&out[k]))continue;
        out[k].count=items[max+i]-items[2*max+i];out[k].row=items[i];k++;
    }
    free(items);
    for(i=0;i<AW_SoldCount() && k<max;i++){   /* what the player sold it (BARTER-SOLD-ITEM-LOST-58) */
        uint32_t ref;int count;
        if(AW_SoldAt(i,&ref,id,sizeof(id),&count) && ref==(uint32_t)reference && ware_of(id,&out[k])){out[k].count=count;out[k].row=-2;k++;}
    }
    /* BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: then what it owns in the place it stands in (aw_inventory.c
     * AW_InventoryOwnedWares: its containers' contents and its loose things), each stacked onto the row of the same
     * thing it carries (OpenMW 0.53 containeritemmodel.cpp update stacks the sources' alike things; a purchase takes
     * from its own pocket first, tradewindow.cpp 209), else a row of its own (AW_DIAL_WARE_PLACE) */
    if((place=(aw_owned_ware_t *)AW_TryMalloc(sizeof(*place)*(size_t)max))!=NULL){
        int m=AW_InventoryOwnedWares(record,place,max);
        for(i=0;i<m;i++){
            for(j=0;j<k && (out[j].row==-2 || Q_strcasecmp(out[j].id,place[i].id));j++);
            if(j<k){out[j].count+=place[i].count;continue;}
            if(k<max && ware_of(place[i].id,&out[k])){out[k].count=place[i].count;out[k].row=AW_DIAL_WARE_PLACE;k++;}
        }
        free(place);
    }
    return k;
}
/* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: aw_inventory.c, declared where it is used (not in aw_inventory.h, which stages
 * key): the copies of a kind worn now and the first one's condition; one copy sold, the one taken off when it is still
 * its own */
int AW_InventoryWornCopies(const aw_state_t *s,const char *id,float *condition,int *stack);
int AW_InventoryRemoveCopy(aw_state_t *s,const char *id,uint32_t serial);
/* the player's inventory (aw_state's items), gold aside. BARTER-SELL-PAGE-HIDES-WORN-KIND-75: a kind with copies worn
 * lists them as a row of their own (WORN 1, or 2 for the ammunition slot's whole stack), after the row of its other
 * copies; both are sold (OpenMW 0.53 mwgui/inventoryitemmodel.cpp update: an equipped stack is its own, Type_Equipped;
 * tradeitemmodel.cpp 197-203 hides only the MERCHANT's worn things; the Barter window takes a worn copy off as it is
 * offered, aw_dialwin.c bw_put). Before, a kind with one copy worn was left out whole. */
int AW_MwscriptPlayerWares(aw_dial_ware_t *out,int max){
    int i,k=0,pass,worn,stack;float wear;aw_value_t row;const aw_value_t *v=&row;aw_inventory_item_t it;
    for(i=0;i<AW_ItemCount(&aw_state) && k<max;i++){
        strcpy(row.id,AW_ITEM_ID(&aw_state,i));row.value=AW_ITEM_ROW(&aw_state,i)->value;
        if(v->value<=0 || !Q_strcasecmp((char *)v->id,"gold_001"))continue;
        worn=AW_InventoryWornCopies(&aw_state,v->id,&wear,&stack);
        for(pass=0;pass<2 && k<max;pass++){   /* the copies not worn, then the worn ones */
            int n=pass?worn:v->value-worn;
            if(n<1 || !ware_of(v->id,&out[k]))continue;
            /* TRANSACTIONS-AS-ORIGINAL-75: a worn thing's value by its condition (OpenMW 0.53 mwgui/tradewindow.cpp
             * getEffectiveValue 38-45: the value times the normalized health, for things that have one); before, a
             * broken weapon sold for a new one's price. The worn copy by its own, the others by the kind's. */
            if(AW_InventoryRead(v->id,&it) && it.health>0)
                out[k].value=(int)((float)out[k].value*(pass?wear:AW_InventoryCondition(v->id)));
            out[k].count=n;out[k].row=-1;out[k].worn=pass?(stack?2:1):0;out[k].serial=0;k++;
        }
    }
    return k;
}
/* --- the merchants' gold (TRANSACTIONS-AS-ORIGINAL-75; aw_dial.h AW_MwscriptMerchant*) --- */
/* the record's gold of RECORD (OpenMW getBaseGold: the NPC's or creature's record), 0 none */
static int merchant_base(const char *record){
    int row;aw_actor_base_t b;
    if(!AW_MwscriptActors() || !record || (row=AW_ActorFind(record))<0 || !AW_ActorBase(row,&b))return 0;
    return b.gold>0x7FFFFFFFu?0x7FFFFFFF:(int)b.gold;
}
/* the game minute now (days since the start and the time of day), held inside the i32 range */
static long merchant_minute(void){
    int year,month,day,hour,minute;long days=AW_ClockDays();
    AW_ClockDate(&year,&month,&day,&hour,&minute);
    if(days<0)days=0;
    if(days>(0x7FFFFFFFL-1440L)/1440L)days=(0x7FFFFFFFL-1440L)/1440L;
    return days*1440L+hour*60L+minute;
}
static long merchant_opened;   /* the minute the conversation opened (a row made in it takes it as its restock) */
int AW_MwscriptMerchantRestock(const char *record,unsigned long reference,int barters){
    static float hours=-1.0f;
    /* the game's own delay (fBarterGoldResetDelay, 24 in Morrowind.esm), read once; an image without it: 24 */
    if(hours<0.0f && (!AW_LevelupGameValue("fBarterGoldResetDelay",&hours) || !(hours>=0.0f && hours<=24.0f*365.0f)))hours=24.0f;
    merchant_opened=merchant_minute();
    return AW_GoldPoolRestock((uint32_t)reference,merchant_base(record),merchant_opened,(long)(hours*60.0f),barters);
}
int AW_MwscriptMerchantGold(const char *record,unsigned long reference){
    return AW_GoldPool((uint32_t)reference,merchant_base(record));
}
int AW_MwscriptMerchantPaid(const char *record,unsigned long reference,int delta){
    if(!AW_GoldPoolAdd((uint32_t)reference,merchant_base(record),delta,merchant_opened))return 0;
    if(delta)AW_MwvmStateChanged();
    return 1;
}
/* MERCHANT-RESTOCK-WARES-RUN-OUT-75: how many of A's own spare copies of ITEM a purchase leaves alone (its record's entry
 * restocks: AW_ActorItemRestocks; the page lists as many, AW_MwscriptStock), 0 when it does not restock */
static int trade_restocks(const aw_actor_t *a,int item){
    int items[64],counts[64],equipped[64],n,i;
    if(!AW_ActorItemRestocks(a,item))return 0;
    n=AW_ActorItems(a,items,counts,equipped,64);
    for(i=0;i<n;i++)if(items[i]==item)return counts[i]-equipped[i];
    return AW_ActorItemCount(a,item);   /* past the first 64 kinds */
}
/* W->serial, buying: how many of the ware this offer has moved already (0 the first); trade_left: how many of those a
 * restocking entry gave and kept. OpenMW 0.53 mwgui/containeritemmodel.cpp removeItem 122-161 takes the offer's whole
 * count over the merchant's own things, its containers and its shelves in turn, and a restocking entry covers as many as
 * it holds and stays: an offer for more goes on into the next place, whose things do leave. */
int AW_MwscriptTrade(const char *record,unsigned long reference,const aw_dial_ware_t *w,int buy,int price){
    static int trade_left;
    aw_actor_t *a=speaker_actor(record,reference);int gold=AW_MwscriptPlayerGold(0),own,got;
    if(!a)return 0;
    if(buy){
        if(gold<price)return 0;
        if(!w->serial)trade_left=0;
        if(w->row==-2){if(!AW_SoldAdd((uint32_t)reference,w->id,-1))return 0;}
        else if(w->row<0 && w->row!=AW_DIAL_WARE_PLACE)return 0;
        /* TRANSACTIONS-AS-ORIGINAL-75: a restocking ware is never used up (OpenMW 0.53 mwgui/containeritemmodel.cpp
         * removeItem 133-138: "If this is a restocking quantity, just don't remove it"); before, it ran out */
        else if((own=w->row<0?0:trade_restocks(a,w->row))>trade_left)trade_left++;
        /* a spare one: it sells nothing it wears; none left on its record, the same thing out of the place (its row
         * stacks the place's: removeItem takes the sources in turn, the merchant's own first).
         * BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: a ware of the place, only there or after its own: out of the
         * merchant's container, or off the shelf (aw_inventory.c AW_InventoryOwnedTake; saved), never marked stolen; a
         * container's restocking things stay (2) */
        else if(w->row<0 || own || AW_ActorRemoveSpare(a,w->row,1)!=1){
            if(!(got=AW_InventoryOwnedTake(record,w->id,trade_left-own)))return 0;
            if(got==2)trade_left++;
        }
        /* DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's words (the window's offer: price 0, its balance after) */
        AW_TX_CAUSE(("bought from %s (reference %lu)",record,reference));
        AW_ItemAdd(&aw_state,w->id,1);AW_MwscriptPlayerGold(-price);
        AW_TX_CAUSE_END();
        /* the price into the merchant's gold (OpenMW tradewindow.cpp 473-474: the pool less the balance) */
        if(!AW_MwscriptMerchantPaid(record,reference,price))Con_Printf("Barter: no memory to keep the merchant's gold.\n");
    }else{
        int row=w->row,items[64],counts[64],equipped[64],n,i;char id[40];
        if(AW_StateGet(&aw_state,AW_ITEM,w->id)<1)return 0;
        /* out of the merchant's gold first: one that cannot pay buys nothing (tradewindow.cpp 421-424, sBarterDialog2) */
        if(!AW_MwscriptMerchantPaid(record,reference,-price))return 0;
        if(row<0){   /* the merchant's own row for the thing when it stocks it (no file-wide search on a sale) */
            n=AW_ActorItems(a,items,counts,equipped,64);
            for(i=0;i<n;i++)if(AW_ActorItemId(items[i],id,sizeof(id)) && !Q_strcasecmp(id,(char *)w->id)){row=items[i];break;}
        }
        if(row>=0 && !AW_ActorAddItem(a,row,1)){   /* the record's change list is full (MERCHANT-ITEM-CAP-58) */
            (void)AW_MwscriptMerchantPaid(record,reference,price);return 0;}   /* its gold back: its row is there */
        if(row<0 && !AW_SoldAdd((uint32_t)reference,w->id,1)){   /* not stocked: kept as sold to this merchant */
            (void)AW_MwscriptMerchantPaid(record,reference,price);
            Con_Printf("Barter: no memory to keep %s at the merchant; it stays with you.\n",w->id);return 0;}
        /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the copy taken off as it was offered goes, its own state with it */
        AW_TX_CAUSE(("sold to %s (reference %lu)",record,reference));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        (void)AW_InventoryRemoveCopy(&aw_state,w->id,(uint32_t)w->serial);AW_MwscriptPlayerGold(price);
        AW_TX_CAUSE_END();
    }
    AW_MwvmStateChanged();
    return 1;
}
/* TRANSACTIONS-AS-ORIGINAL-75 (aw_dial.h): a thing the player stole from the merchant (its record) or from its
 * faction, offered back to it (OpenMW 0.53 mwmechanics/mechanicsmanagerimp.cpp isItemStolenFrom 982-1002) */
int AW_MwscriptStolenFrom(const char *record,unsigned long reference,const char *id){
    aw_actor_t *a;aw_actor_base_t b;char faction[AW_LEDGER_STOLEN_ID+1];
    if(!aw_ledger_on || !record || !record[0] || !id || !id[0])return 0;
    if(AW_LedgerStolenCount(&aw_ledger,id,record,0)>0)return 1;
    a=speaker_actor(record,reference);
    return a && a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b) && b.faction!=AW_ACTOR_NONE &&
           AW_ActorString(b.faction,faction,sizeof(faction)) && faction[0] && AW_LedgerStolenCount(&aw_ledger,id,faction,1)>0;
}
/* the confiscation (confiscateStolenItemToOwner 1004-1046): of COUNT, as many as were stolen from the merchant itself
 * go from the player to it, the stolen pair down by them, and the theft of their value reported (commitCrime
 * OT_Theft; things carried keep no faction, so the owner is the merchant). The number moved. */
int AW_MwscriptConfiscate(const char *record,unsigned long reference,const aw_dial_ware_t *w,int count){
    aw_actor_t *a=speaker_actor(record,reference);aw_inventory_item_t it;
    int n=aw_ledger_on?AW_LedgerStolenCount(&aw_ledger,w->id,record,0):0,have=AW_StateGet(&aw_state,AW_ITEM,w->id),row=-1;
    int items[64],counts[64],equipped[64],m,i;char id[40];
    if(n>count)n=count;
    if(n>have)n=have;
    if(n>0 && a){
        m=AW_ActorItems(a,items,counts,equipped,64);   /* its own row for the thing when it has one, as a sale finds it */
        for(i=0;i<m;i++)if(AW_ActorItemId(items[i],id,sizeof(id)) && !Q_strcasecmp(id,(char *)w->id)){row=items[i];break;}
        if(row>=0?!AW_ActorAddItem(a,row,n):!AW_SoldAdd((uint32_t)reference,w->id,n))
            Con_Printf("Barter: no memory to give %s back to the merchant; it is taken all the same.\n",w->id);
    }
    if(n>0){
        /* DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's words */
        AW_TX_CAUSE(("taken back by %s (reference %lu): stolen from it (sNotifyMessage49; OpenMW "
                     "confiscateStolenItemToOwner)",record,reference));
        AW_ItemAdd(&aw_state,w->id,-n);
        AW_TX_CAUSE_END();
        AW_LedgerStolenAdd(&aw_ledger,w->id,record,0,-n);
        AW_MwvmStateChanged();
    }
    /* the theft at the moment it happens, through the take paths' own hook (aw_crime.c inventory_theft) */
    if(aw_inventory_theft)aw_inventory_theft(record,0,w->id,n>0?n:0,AW_InventoryRead(w->id,&it)?it.value:0);
    return n>0?n:0;
}
/* TRANSACTIONS-AS-ORIGINAL-75 (aw_dial.h): a bribe the speaker took goes into its own gold (OpenMW 0.53
 * mwdialogue/dialoguemanagerimp.cpp persuade 549-563); before, the player's gold went nowhere */
int AW_MwscriptGiveSpeakerGold(const char *record,unsigned long reference,int gold){
    if(!AW_ActorGiveGold(speaker_actor(record,reference),gold))return 0;
    AW_MwvmStateChanged();
    return 1;
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_dial.h): the speaker's own gold, as the bribe above goes into it; read only
 * (no actor record made), -1 when it has none */
int AW_MwscriptSpeakerGold(const char *record,unsigned long reference){
    int row;aw_actor_t *a;
    if(!AW_MwscriptActors() || !record || (row=AW_ActorFind(record))<0 || row==AW_ACTOR_NONE ||
       !(a=AW_ActorGet((uint32_t)reference,row,0)))
        return -1;
    return AW_ActorGold(a);
}
/* Repair (OpenMW MerchantRepair, and the repair tools' list, REPAIR-WITH-TOOLS-70): the player's weapons and armour
 * below their full health, equipped ones too, with the record's health and the current points. ROW -1: the kind's
 * plain copies (COUNT of them); ROW = a slot: the worn copy that is its own instance (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66:
 * the worn copy of a kind carried twice or more keeps its own wear; REPAIR-WORN-COPY-NOT-LISTED-70: before, its wear
 * was never listed, as only the kind's condition was read). Mending sets the listed copy's condition. */
int AW_MwscriptRepairables(aw_dial_ware_t *out,int *maximum,int *durability,int max){
    int i,k=0,s,plain;aw_inventory_item_t it;aw_value_t row;const aw_value_t *v=&row;
    for(i=0;i<AW_ItemCount(&aw_state) && k<max;i++){
        int full,now;
        strcpy(row.id,AW_ITEM_ID(&aw_state,i));row.value=AW_ITEM_ROW(&aw_state,i)->value;
        if(v->value<=0 || !AW_InventoryRead(v->id,&it) || (it.category!=AW_INV_WEAPON && it.category!=AW_INV_ARMOUR))continue;
        full=(int)it.health;
        if(full<=0)continue;
        for(s=0;s<AW_INVENTORY_SLOTS && k<max;s++){
            if(strcmp(aw_state.inventory.equipped[s],v->id) || AW_ItemInstFind(&aw_state,aw_state.inventory.equipped_serial[s])<0)
                continue;
            /* whole points as the information shows them, rounded (REPAIR-ROW-CONDITION-POINT-LOST-73: a cut lost one) */
            now=AW_InventoryConditionPoints(AW_InventorySlotCondition(&aw_state,s),it.health);
            if(now>=full || !ware_of(v->id,&out[k]))continue;
            out[k].count=1;out[k].row=s;maximum[k]=full;durability[k]=now;k++;
        }
        plain=AW_ItemPlain(&aw_state,i);
        if(plain<=0 || k>=max)continue;
        now=AW_InventoryConditionPoints(AW_InventoryCondition(v->id),it.health);
        if(now>=full || !ware_of(v->id,&out[k]))continue;
        out[k].count=plain;out[k].row=-1;maximum[k]=full;durability[k]=now;k++;
    }
    return k;
}
int AW_MwscriptMend(const char *id){return AW_InventorySetCondition(id,1);}
/* a listed copy's condition set to SHARE (ROW as AW_MwscriptRepairables gives it: -1 the kind's plain copies, else the
 * worn copy of that slot); 1 done. REPAIR-HELD-GEAR-UNDONE-BY-FIGHT-SHEET-75: the fight's sheet of the player, kept
 * while a fight goes on, a weapon is readied or fatigue is below full (aw_combat.c), holds the weapon's and the shield's
 * condition and writes them back into the worn copies before every swing's wear, change of gear and save
 * (AW_CombatEquipmentStore); so the sheet reads the mended gear at once (AW_CombatEquipmentChanged: the condition and the
 * armour rating), else its old condition undid the repair. OpenMW keeps one state, the item's (repair.cpp 64-66,
 * merchantrepair.cpp 157). No store before: the rows were read from the inventory, and a store could make a plain worn
 * copy its own instance before a row -1 mend of the kind's copies (aw_inventory.c AW_InventorySlotSetCondition). */
int AW_MwscriptMendCopy(const char *id,int row,float share){
    int ok;
    if(row>=0 && row<AW_INVENTORY_SLOTS)
        ok=!strcmp(aw_state.inventory.equipped[row],id) && AW_InventorySlotSetCondition(&aw_state,row,share);
    else ok=AW_InventorySetCondition(id,share);
    if(ok)AW_CombatEquipmentChanged();
    return ok;
}
/* AUTODIAL-NO-SERVICE-ROW-STEP-76 (aw_dial.h): a listed copy's condition in whole points as AW_MwscriptRepairables lists
 * it (ROW -1 the kind's plain copies, else the worn copy of that slot) and *MAXIMUM the record's health; -1 when the
 * slot holds another kind, the kind has no plain copy carried, or ID is no weapon or armour with health. Read only, for
 * dbg autodialogue's verdict on a piece mended (OpenMW 0.53 merchantrepair.cpp 156-157 sets it to its maximum). A worn
 * copy mended to full may be a plain copy again (AW_InventorySlotSetCondition merges it): the slot reads the kind's then,
 * as the page does. */
int AW_MwscriptCopyCondition(const char *id,int row,int *maximum){
    aw_inventory_item_t it;int i;
    if(maximum)*maximum=-1;
    if(!id || !id[0] || !AW_InventoryRead(id,&it) || (it.category!=AW_INV_WEAPON && it.category!=AW_INV_ARMOUR) ||
       !((int)it.health>0))
        return -1;
    if(maximum)*maximum=(int)it.health;
    if(row>=0 && row<AW_INVENTORY_SLOTS)
        return strcmp(aw_state.inventory.equipped[row],id)?-1:
            AW_InventoryConditionPoints(AW_InventorySlotCondition(&aw_state,row),it.health);
    for(i=0;i<AW_ItemCount(&aw_state);i++)
        if(!strcmp(AW_ITEM_ID(&aw_state,i),id))
            return AW_ItemPlain(&aw_state,i)>0?AW_InventoryConditionPoints(AW_InventoryCondition(id),it.health):-1;
    return -1;
}
/* Spellmaking (OpenMW SpellCreationDialog / EffectEditorBase::startEditing): the effects the player may use, those of
 * the plain spells he knows and of the spells he made, each effect with its skill or attribute once */
int AW_MwscriptKnownEffects(aw_spell_effect_t *out,int max){
    aw_actor_t *p=player_record();int held[64],n=p?AW_ActorSpells(p,held,64):0,i,j,k=0,m,type;aw_spell_effect_t e[8];
    char name[8];int cost;
    for(i=0;i<n+AW_MadeSpellCount();i++){
        if(i<n){
            if(!AW_ActorSpellInfo(held[i],&type,name,sizeof(name),&cost) || type!=0)continue;
            m=AW_ActorSpellEffects(held[i],e,8);
        }else{
            const aw_made_spell_t *s=AW_MadeSpellAt(i-n);
            m=s?s->effects:0;
            for(j=0;j<m;j++)e[j]=s->effect[j];
        }
        for(j=0;j<m && k<max;j++){
            int q,seen=0;
            for(q=0;q<k;q++)if(out[q].effect==e[j].effect && out[q].skill==e[j].skill && out[q].attribute==e[j].attribute)seen=1;
            if(!seen)out[k++]=e[j];
        }
    }
    return k;
}
/* Enchanting (OpenMW EnchantingDialog): the player's things that can take an enchantment (not enchanted, enchantment
 * points above 0: weapons, armour, clothing, books), with their points and kind */
int AW_MwscriptEnchantables(aw_dial_ware_t *out,int *points,int *kind,int max){
    int i,k=0;aw_inventory_item_t it;aw_value_t row;const aw_value_t *v=&row;
    for(i=0;i<AW_ItemCount(&aw_state) && k<max;i++){
        strcpy(row.id,AW_ITEM_ID(&aw_state,i));row.value=AW_ITEM_ROW(&aw_state,i)->value;
        if(v->value<=0 || !AW_InventoryRead(v->id,&it) || it.enchantment[0] || it.enchant_capacity<=0)continue;
        if(it.category!=AW_INV_WEAPON && it.category!=AW_INV_ARMOUR && it.category!=AW_INV_CLOTHING && it.category!=AW_INV_BOOK)continue;
        if(!ware_of(v->id,&out[k]))continue;
        out[k].count=v->value;out[k].row=-1;points[k]=it.enchant_capacity;
        kind[k]=it.category==AW_INV_WEAPON?AW_DIAL_ENCHANT_WEAPON:it.category==AW_INV_BOOK?AW_DIAL_ENCHANT_BOOK:AW_DIAL_ENCHANT_WORN;
        /* ENCHANTING-61: a weapon's class (it.weapon is 1 + the original type): 10 a bow and 11 a crossbow are ranged, 12
         * a thrown weapon, 13 an arrow and 14 a bolt are projectiles (OpenMW getWeaponType's class), each its own cast
         * styles; one item at a time, as the original's projectile setting (0) has it */
        if(it.category==AW_INV_WEAPON && (it.weapon==10 || it.weapon==11))kind[k]=AW_DIAL_ENCHANT_RANGED;
        if(it.category==AW_INV_WEAPON && it.weapon>=12 && it.weapon<=14)kind[k]=AW_DIAL_ENCHANT_PROJECTILE;
        k++;
    }
    return k;
}
/* the enchanting: the item and the filled gem leave the inventory (Azura's Star stays, emptied), the made item comes;
 * its id aw_made_N. 1 done. */
int AW_MwscriptEnchant(const aw_made_item_t *made,int gem){
    char id[48],gem_id[40];int creature,n;
    if(!made || !AW_GemAt(gem,gem_id,sizeof(gem_id),&creature) || AW_StateGet(&aw_state,AW_ITEM,made->base)<1)return 0;
    if((n=AW_MadeItemAdd(made))<0)return 0;
    Q_snprintf(id,sizeof(id),"%s%d",AW_MADE_ITEM_PREFIX,n);
    /* DBG-GOLD-TRANSACTION-LOG-75: the item and the gem given, the made item received, one sum (OpenMW enchanting.cpp
     * create: the soul gem and the old item removed, the new one added) */
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("enchanting: %s made of %s with %s",made->name,made->base,gem_id));
    AW_ItemAdd(&aw_state,made->base,-1);AW_ItemAdd(&aw_state,id,1);
    AW_GemRemove(gem);
    if(Q_strcasecmp(gem_id,"misc_soulgem_azura"))AW_ItemAdd(&aw_state,gem_id,-1);
    AW_TX_CAUSE_END();
    AW_TX_DEAL_CLOSE(("enchanting: %s (%s)",made->name,id));
    AW_MwvmStateChanged();
    return 1;
}
/* one stat of the speaker's actor record (AWA_*): the enchanter's Enchant and Intelligence for its chance */
float AW_MwscriptSpeakerStat(const char *record,unsigned long reference,int stat){
    aw_actor_t *a=speaker_actor(record,reference);
    return a?AW_ActorStat(a,stat):0;
}
/* --- dialogue result scripts (DIALOGUE-COMPLETE-58) ---
 * The answer's result text is found in the DRSC rows (on disk, sorted by the text's FNV-1a hash, its length, the
 * speaker's script) by its hash and length, so a hash collision with another length never runs another text's
 * script; of the rows for the text, the one compiled with the speaker's own script runs on its instance. */
static unsigned long results_run,results_missing,results_broken;
/* MWSCRIPT-RESULT-LONG-FRAME-62: a result held its frame 4.6 to 8.4 s: every result opened the file and binary-searched
 * the 7,411 DRSC rows on disk, each probe a seek that refilled the 16 KB file buffer. Now the file is opened once (a
 * 1 KB buffer, kept open as the strings' handle is), the DRSC index is read when a talk opens, and a result reads one
 * block of 64 rows (768 bytes) into memory, which the probes then use. */
static FILE *results_file;static long results_base;
static unsigned char results_block[12*AW_DRSC_BLOCK];static long results_block_at=-1;static uint32_t results_block_bytes;
static unsigned long results_reads;   /* disk reads for the DRSC rows (the test and dbg count) */
static int results_open(void){
    if(!results_file){
        extern int com_fopen_buffer;int got;
        com_fopen_buffer=1024;got=COM_FOpenFile(FILE_NAME,&results_file);com_fopen_buffer=0;
        if(got<=0 || !results_file){if(results_file)fclose(results_file);results_file=NULL;return 0;}
        results_base=ftell(results_file);results_block_at=-1;
    }
    return 1;
}
/* the file's bytes at OFFSET (from its start), for the DRSC rows: served from the block in memory when it holds them */
static int read_file_at(void *user,uint32_t offset,void *out,uint32_t bytes){
    uint32_t off,rows,size,at;(void)user;
    if(!results_file)return 0;
    if(AW_MwvmSection("DRSC",&off,&rows,&size) && offset>=off && offset+bytes<=off+12u*rows){
        at=off+(offset-off)/sizeof(results_block)*sizeof(results_block);
        if(results_block_at!=(long)at){
            uint32_t n=off+12u*rows-at;if(n>sizeof(results_block))n=sizeof(results_block);
            results_reads++;results_block_at=-1;
            if(fseek(results_file,results_base+(long)at,SEEK_SET) || fread(results_block,1,n,results_file)!=n)return 0;
            results_block_at=(long)at;results_block_bytes=n;
        }
        if(offset-at+bytes>results_block_bytes)return 0;
        memcpy(out,results_block+(offset-at),bytes);return 1;
    }
    results_reads++;
    return !fseek(results_file,results_base+(long)offset,SEEK_SET) && fread(out,1,bytes,results_file)==bytes;
}
static void results_close(void){if(results_file){fclose(results_file);results_file=NULL;}results_block_at=-1;}
/* the index's reads (every block's first row, in order): each block read whole and in sequence, so the section is
 * read once from start to end (no seek between blocks), about 89 KB, at the scripts' load */
static long index_next=-1;
static int read_index_row(void *user,uint32_t offset,void *out,uint32_t bytes){
    uint32_t off,rows,size,n;(void)user;
    if(!results_file || !AW_MwvmSection("DRSC",&off,&rows,&size) || offset<off)return 0;
    n=off+12u*rows-offset;if(n>sizeof(results_block))n=sizeof(results_block);
    if(n<bytes)return 0;
    if(index_next!=(long)offset && fseek(results_file,results_base+(long)offset,SEEK_SET))return 0;
    results_reads++;results_block_at=-1;
    if(fread(results_block,1,n,results_file)!=n){index_next=-1;return 0;}
    index_next=(long)offset+(long)n;
    memcpy(out,results_block,bytes);return 1;
}
/* the scripts' load and a talk's open (aw_dialwin.c): the DRSC index read once per load, so a result reads one block */
void AW_MwscriptResultsPrepare(void){
    if(AW_MwvmLoaded() && results_open()){index_next=-1;AW_MwvmDialogueIndex(read_index_row,NULL);index_next=-1;}
}
/* --- the original's console commands (MW-CONSOLE-COMMANDS-62, aw_mwconsole.h): a stat line runs through host_actor,
 * the call a compiled SetStrength or GetHealth makes; the player now (a target from the console finder later) --- */
static void console_exec(const char *text){
    if(!strncmp(text,"toggle ",7)){
        /* v0.0.63 (MW-CONSOLE-COMMANDS-62): an alias's "toggle CVAR" flips an AmiWind switch 0 <-> 1 (the original's
         * console-only toggles: ToggleCombatStats, ToggleLights), no new command */
        cvar_t *v=Cvar_FindVar((char *)text+7);
        if(!v){Con_Printf("%s: no such setting\n",text+7);return;}
        Cvar_SetValue(v->name,v->value?0.0f:1.0f);
        Con_Printf("%s %s\n",v->name,v->value?"on":"off");return;
    }
    Cbuf_InsertText("\n");Cbuf_InsertText((char *)text);
}
/* the console target (dbg mw target: picked in the finder or named): an entity and its id; 0 none (the player) */
static int console_entity;static char console_id[64];
static const char *edict_id(edict_t *e){
    eval_t *v=e?field_source(e):NULL;
    return v && v->string?pr_strings+v->string:NULL;
}
/* TARGET as a line names it ("" the console target or else the player; "player"; a reference's id: the nearest
 * entity of that id on this map, as AIFollow finds its target); NULL none */
static edict_t *console_resolve(const char *target){
    int i;float best=0;edict_t *found=NULL;
    if(!sv.active || !sv_player)return NULL;
    if(!target[0]){
        if(console_entity>0 && console_entity<sv.num_edicts){
            edict_t *e=EDICT_NUM(console_entity);const char *id=edict_id(e);
            if(!e->free && id && !Q_strcasecmp((char *)id,console_id))return e;
            console_entity=0;Con_Printf("The console target %s is gone; lines run on the player.\n",console_id);
        }
        return sv_player;
    }
    if(!Q_strcasecmp((char *)target,"player"))return sv_player;
    for(i=1;i<sv.num_edicts;i++){
        edict_t *x=EDICT_NUM(i);const char *id;vec3_t d;float dd;
        if(x->free || !(id=edict_id(x)) || Q_strcasecmp((char *)id,(char *)target))continue;
        VectorSubtract(x->v.origin,sv_player->v.origin,d);dd=DotProduct(d,d);
        if(!found || dd<best){found=x;best=dd;}
    }
    return found;
}
/* WORLD-BUTTONS-62 / MARKS-SUMMON-CARRIERS-NOT-LIVE-63 round two: a reference the CHIM world keeps without an edict
 * (an activator, a placed item, a portcullis: drawn as placements, their scripts attached as instances with their
 * spots, aw_mwhost.c attach_map) was out of the console's reach, which searched edicts only, so
 * "ex_gg_gateswitch_01"->Activate and "misc_dwrv_cursed_coin00"->Activate answered "no such reference here". Here the
 * scripts' own object table (OBJS: id, reference when placed once, own script) names it: a row of that id whose
 * reference is attached on this map or is a scripted mover, or whose own script runs on an attached instance here
 * (an id placed more than once: the instance nearest the player). Only rows with such a match have their id read
 * from disk: a few string reads per console line, never a frame of play. REF and ORIGIN (map units) out; 1 found. */
static unsigned long console_placements;
/* WORLD-BUTTONS-62 / MARKS-SUMMON-CARRIERS-NOT-LIVE-63 round three (the v0.0.64-dev1 check: the switches and the coin
 * still "no such reference here"): OBJS holds only the objects a script NAMES; the Ghostgate switches (their own
 * scripts GG_OpenGate1/2, each placed on both sides) and the cursed coins are named by no script, so the lookup above
 * never had a row for them. BNAM (tools/mwscript/awms.py bound_name_rows, on disk) lists every placed scripted
 * reference by the FNV-1a of its folded id: a binary search there (about 13 reads of 8 bytes), then each reference of
 * that id is matched to an attached instance on this map (the nearest), or to a scripted mover. 1 found. */
static unsigned long console_bound_reads;
static int console_bound(const char *target,uint32_t *ref,float origin[3]){
    uint32_t off,rows,bytes,lo=0,hi,h,at,r;unsigned char b[8];int i,ni=AW_MwvmInstanceCount(),found=0;float best=0;
    char folded[64];
    for(i=0;target[i] && i<(int)sizeof(folded)-1;i++)folded[i]=(char)tolower((unsigned char)target[i]);
    folded[i]=0;
    if(!sv_player || !AW_MwvmSection("BNAM",&off,&rows,&bytes) || !rows)return 0;
    h=AW_MwvmTextHash(folded,i);hi=rows;
    while(lo<hi){   /* the first row of hash H */
        uint32_t mid=(lo+hi)/2,v;
        console_bound_reads++;
        if(actor_read(NULL,off+8u*mid,b,4))return 0;
        v=((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|b[3];
        if(v<h)lo=mid+1;else hi=mid;
    }
    for(at=lo;at<rows;at++){
        console_bound_reads++;
        if(actor_read(NULL,off+8u*at,b,8))break;
        if((((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|b[3])!=h)break;
        r=((uint32_t)b[4]<<24)|((uint32_t)b[5]<<16)|((uint32_t)b[6]<<8)|b[7];
        for(i=0;i<ni;i++){
            aw_mwvm_instance_t *in=AW_MwvmInstance(i);vec3_t d;float dd;
            if(!in || !(in->flags&AWI_USED) || (in->flags&AWI_GLOBAL) || in->reference!=r)continue;
            VectorSubtract(in->origin,sv_player->v.origin,d);dd=DotProduct(d,d);
            if(!found || dd<best){found=1;best=dd;*ref=r;VectorCopy(in->origin,origin);}
        }
        if(!found && AW_MoverOrigin(r,origin)){*ref=r;found=1;}
    }
    if(found)console_placements++;
    return found;
}
static int console_placement(const char *target,uint32_t *ref,float origin[3]){
    int k,i,n=AW_MwvmObjectCount(),ni=AW_MwvmInstanceCount(),found=0;float best=0;char id[64];
    if(!sv_player)return 0;
    for(k=0;k<n;k++){
        uint32_t r=AW_MwvmObjectReference(k);int script=AW_MwvmObjectScript(k),named=0;
        for(i=0;i<ni;i++){
            aw_mwvm_instance_t *in=AW_MwvmInstance(i);vec3_t d;float dd;
            if(!in || !(in->flags&AWI_USED) || (in->flags&AWI_GLOBAL) || !in->reference)continue;
            if(r?in->reference!=r:(script==AWM_NONE || (int)in->script!=script))continue;
            if(!named){named=read_string(AW_MwvmObjectId(k),id,sizeof(id)) && !Q_strcasecmp(id,(char *)target)?1:-1;}
            if(named<0)break;
            VectorSubtract(in->origin,sv_player->v.origin,d);dd=DotProduct(d,d);
            if(!found || dd<best){found=1;best=dd;*ref=in->reference;VectorCopy(in->origin,origin);}
        }
        if(!found && r && !named && AW_MoverOrigin(r,origin) && read_string(AW_MwvmObjectId(k),id,sizeof(id)) &&
           !Q_strcasecmp(id,(char *)target)){*ref=r;found=1;}
        if(found){console_placements++;return 1;}
    }
    return console_bound(target,ref,origin);
}
/* the line's target as the VM's own: the player, or a scratch instance on the reference (AW_MWVM_SELF, as a script's
 * own reference is found); 0 none */
static int console_begin(const char *target,int *instance,int *who,edict_t **edict){
    edict_t *e=console_resolve(target);eval_t *r;
    *instance=-1;*who=AW_MWVM_PLAYER;*edict=e;
    if(!e && target[0]){   /* a placement without an edict: its reference (round two of the v0.0.63 release check) */
        uint32_t ref=0;float at[3];
        if(!console_placement(target,&ref,at) || (*instance=AW_MwvmScratch(ref,-1))<0)return 0;
        (void)AW_MoverOrigin(ref,at);   /* a mover: where it stands now */
        AW_MwvmSetOrigin(*instance,at);
        *who=AW_MWVM_SELF;
        return 1;
    }
    if(!e)return 0;
    if(e==sv_player)return 1;
    if(!(r=field_ref(e)) || r->_float<=0)return 0;
    if((*instance=AW_MwvmScratch((uint32_t)r->_float,NUM_FOR_EDICT(e)))<0)return 0;
    /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: where it stands now, as an attached instance's origin follows its edict
     * each frame: GetPos on a named reference read the scratch's empty origin (0 0 0) */
    AW_MwvmSetOrigin(*instance,e->v.origin);
    *who=AW_MWVM_SELF;
    return 1;
}
static int console_stat(const char *target,int verb,int stat,float *value){
    static const int verbs[4]={AWV_GET,AWV_SET,AWV_MOD,AWV_MODCURRENT};
    aw_mwcell_t v,out;int whole=stat>=AWA_LEVEL,k,who;edict_t *e;
    if(!AW_MwscriptActors() || !console_begin(target,&k,&who,&e))return 0;
    if(whole)v.i=(int32_t)*value;else v.f=*value;
    out=host_actor(k,who,verbs[verb],stat,v);
    AW_MwvmScratchEnd(k);
    if(verb==AW_MWCON_GET)*value=whole?(float)out.i:out.f;
    return 1;
}
/* the AITM row of an item id (the actor table's items: what an actor carries or a script names), -1 none; the ASPT
 * row of a spell id. A scan of the rows on disk: a console line, never a frame of play */
static unsigned long console_id_probes;   /* rows read by the id lookups */
static int console_row_id(int spell,int row,char *s,int capacity){   /* the id string of an AITM / ASPT row */
    uint32_t off,rows,bytes;unsigned char b[4];aw_item_t it;
    console_id_probes++;
    if(!spell)return AW_ActorItem(row,&it) && read_string(it.id,s,capacity);
    /* actor_read answers 0 when it read (the actor table's reader convention, non-zero a failure) */
    return AW_MwvmSection("ASPT",&off,&rows,&bytes) && !actor_read(NULL,off+4u*(uint32_t)row,b,4) &&
           read_string((b[0]<<8)|b[1],s,capacity);
}
static int id_compare(const char *a,const char *b){   /* folded, unsigned bytes: the builder's sort (cp1252) */
    for(;;a++,b++){
        int x=tolower((unsigned char)*a),y=tolower((unsigned char)*b);
        if(x!=y || !x)return x-y;
    }
}
/* the row of an item (SPELL 0, AITM) or spell (1, ASPT) id: a binary search over the build's sorted index (AIDX,
 * ASPX: about 13 probes), else (an older file) a scan of every row; -1 none */
static int console_row(int spell,const char *id){
    uint32_t off,rows,bytes,lo=0,hi;unsigned char b[2];char s[64];int row,c;
    if(AW_MwvmSection(spell?"ASPX":"AIDX",&off,&rows,&bytes) && rows){
        hi=rows;
        while(lo<hi){
            uint32_t mid=(lo+hi)/2;
            /* UNDERWATER-BREATH-62 round three: actor_read answers non-zero on a FAILED read; this test was inverted,
             * so every indexed id lookup (getspell, a trap's spell, additem of a known item) gave up at its first
             * successful probe: player->getspell "argonian breathing" answered 0 for a player holding the spell */
            if(actor_read(NULL,off+2u*mid,b,2))return -1;
            row=(b[0]<<8)|b[1];
            if(!console_row_id(spell,row,s,sizeof(s)))return -1;
            if(!(c=id_compare(s,id)))return row;
            if(c<0)lo=mid+1;else hi=mid;
        }
        return -1;
    }
    if(!AW_MwvmSection(spell?"ASPT":"AITM",&off,&rows,&bytes))return -1;
    for(lo=0;lo<rows;lo++)if(console_row_id(spell,(int)lo,s,sizeof(s)) && same_id(s,id))return (int)lo;
    return -1;
}
static int console_item_row(const char *id){return console_row(0,id);}
static int console_spell_row(const char *id){return console_row(1,id);}
/* PLAYER-SHOT-ROUND-NOT-KEPT-70 (aw_combat.c aw_combat_keep_round; not in aw_combat.h, the CHIM world's key): the round
 * ID of the player's shot that E, the actor it struck, keeps (OpenMW 0.53 apps/openmw/mwmechanics/combat.cpp
 * projectileHit 295-309: the victim's container store gains one of the projectile's id; read, not copied), onto E's live
 * record as the round of an actor's shot is (aw_combat.c shot_hit_actor): the round's row by the build's id index
 * (console_item_row: about 13 short reads, only on a hit that keeps one), else, an id no row names, beside the record's
 * rows under E's reference (AW_ActorShareGive's rule for a thing its record has no row for; kept and saved). Where a
 * body's search does not list the record's changes yet, that is BODY-SEARCH-NOT-ACTOR-RECORD-70. */
static int keep_round(edict_t *e,const char *id){
    aw_actor_t *a=e && !e->free?record_of_edict(e):NULL;aw_item_t it;int row;uint32_t ref;
    if(!a || !id || !*id)return 0;
    if((row=console_item_row(id))>=0 && AW_ActorItem(row,&it) && it.kind!=AWK_UNKNOWN && AW_ActorAddItem(a,row,1)){
        AW_MwvmStateChanged();return 1;}
    if(!(ref=ref_of_edict(e)) || !AW_SoldAdd(ref,id,1))return 0;
    AW_MwvmStateChanged();return 1;
}
/* TRAPS-WHEN-OPENED-63 (aw_hinged_door.c AW_TrapSpring): the trap spell's ASPT row (the builder gives every trap
 * spell one, tools/mwscript/actors.py) cast by the trapped object on the player (OpenMW 0.53 actiontrap.cpp: the
 * trap source casts on the actor who opened it); the object is no actor, so its Touch and Target effects land on the
 * player. One id lookup on disk (about 13 probes) per sprung trap, never per frame. 1 when it landed. */
static int trap_cast(const char *spell){
    int row=console_spell_row(spell);
    return row>=0 && AW_CastOn(NULL,NULL,row)>0;
}
static float console_number(const char *s){return (float)Q_atof((char *)s);}
/* --- v0.0.68 (MW-CONSOLE-COMMANDS-62): ChangeWeather and ModRegion typed on the console. A script line gets its region
 * as the index the compiler works out (tools/mwscript/codegen.py hostcall: the region catalogue's order); a typed line
 * names the region by its id, found here in the compiled file's region table (RGNS, tools/mwscript/awms.py
 * region_rows: the same list in the same order), and the call then goes the way a compiled line's does (host_call
 * AWF_CHANGEWEATHER / AWF_MODREGION -> aw_weather.c, saved with the scripts' weather, cleared by New Game). Rules from
 * OpenMW apps/openmw/mwscript/skyextensions.cpp OpChangeWeather (79-96: a region the game has not is reported and
 * changes nothing) and OpModRegion (98-127: the chances given, each 0..100, none for the weathers past them), read, not
 * copied. Disk reads only while a line runs or dbg weather prints: a 2-byte row and its id per region --- */
static int region_row_id(int row,char *s,int capacity){
    uint32_t off,rows,bytes;unsigned char b[2];
    s[0]=0;
    if(row<0 || !AW_MwscriptActors() || !AW_MwvmSection("RGNS",&off,&rows,&bytes) || (uint32_t)row>=rows)return 0;
    return !actor_read(NULL,off+2u*(uint32_t)row,b,2) && read_string((b[0]<<8)|b[1],s,capacity)>0;
}
int AW_MwscriptRegionId(int region,char *out,int capacity){return out && capacity>1 && region_row_id(region,out,capacity);}
static void append_text(char *out,int capacity,int *at,const char *text){   /* *AT the length so far, cut at CAPACITY */
    while(*text && *at<capacity-1)out[(*at)++]=*text++;
    out[*at]=0;
}
/* the row of region id ID in RGNS (-1 none; -2 no table: an older file or the scripts off); LIST the table's ids */
static int console_region(const char *id,char *list,int capacity){
    uint32_t off,rows,bytes,i;char s[64];int at=0,found=-1;
    list[0]=0;
    if(!AW_MwscriptActors() || !AW_MwvmSection("RGNS",&off,&rows,&bytes) || !rows)return -2;
    for(i=0;i<rows;i++){
        if(!region_row_id((int)i,s,sizeof(s)))continue;
        if(found<0 && same_id(s,id))found=(int)i;
        if(at)append_text(list,capacity,&at,", ");
        append_text(list,capacity,&at,"\"");append_text(list,capacity,&at,s);append_text(list,capacity,&at,"\"");
    }
    return found;
}
static int console_whole(const char *s){   /* a whole number as typed (a sign, then digits) */
    if(*s=='-' || *s=='+')s++;
    if(!isdigit((unsigned char)*s))return 0;
    while(isdigit((unsigned char)*s))s++;
    return !*s;
}
static void console_weather(int k,int who,int command,const aw_mwcon_line_t *l,char *answer,int capacity){
    static char list[400];
    aw_mwcell_t numbers[1+AW_WEATHERS],result;unsigned char strings[2]={0,0};const unsigned char *c;
    const char *name=AW_MwConsoleCommandName(command,NULL);unsigned long before=weather_calls;int region,n,i,w;
    region=console_region(l->arg[0],list,(int)sizeof(list));
    if(region==-2){
        Q_snprintf(answer,capacity,"%s: no region table in the compiled scripts (an older id1/mwscript.awm, or dbg mwscript off).\n",name);
        return;
    }
    if(region<0){Q_snprintf(answer,capacity,"%s: no region \"%s\" in this image; its regions: %s\n",name,l->arg[0],list);return;}
    memset(numbers,0,sizeof(numbers));result.i=0;numbers[0].i=region;
    if(command==AW_MWCON_CHANGEWEATHER){
        w=console_whole(l->arg[1])?(int)console_number(l->arg[1]):-1;
        if(w<0 || w>=AW_WEATHERS){
            Q_snprintf(answer,capacity,"%s: the weather is a number, 0 (%s) to %d (%s).\n",name,aw_weather_names[0],
                       AW_WEATHERS-1,aw_weather_names[AW_WEATHERS-1]);
            return;
        }
        numbers[1].i=w;n=2;
    }else{
        for(n=1;n<l->args && n<=AW_WEATHERS;n++){
            if(!console_whole(l->arg[n])){Q_snprintf(answer,capacity,"%s: the chances are whole numbers, 0 to 100.\n",name);return;}
            numbers[n].i=(int32_t)console_number(l->arg[n]);
        }
    }
    host_call(k,who,command==AW_MWCON_CHANGEWEATHER?AWF_CHANGEWEATHER:AWF_MODREGION,numbers,n,strings,0,&result);
    region_row_id(region,list,(int)sizeof(list));   /* the id as its record writes it */
    if(weather_calls==before){
        Q_snprintf(answer,capacity,"%s \"%s\": not kept (this image has no region weather table).\n",name,list);
        return;
    }
    if(command==AW_MWCON_CHANGEWEATHER){
        w=AW_WeatherForced();
        Q_snprintf(answer,capacity,"%s \"%s\" (region %d) -> %s (%d) until the region's next weather change%s%s%s\n",name,
                   list,region,aw_weather_names[numbers[1].i],(int)numbers[1].i,w>=0?"; dbg weather forces ":"",
                   w>=0?aw_weather_names[w]:"",w>=0?" (dbg weather auto shows the region's)":"");
        return;
    }
    c=AW_WeatherRegionChances(region);
    i=Q_snprintf(answer,capacity,"%s \"%s\" (region %d) -> chances",name,list,region);
    for(n=0;c && n<AW_WEATHERS && i>0 && i<capacity;n++)
        i+=Q_snprintf(answer+i,(size_t)(capacity-i)," %s %d",aw_weather_names[n],(int)c[n]);
    if(i>0 && i<capacity)Q_snprintf(answer+i,(size_t)(capacity-i)," for the rest of the game\n");
}
/* --- v0.0.68 (MW-CONSOLE-COMMANDS-62): BecomeWerewolf and SetWerewolfAcrobatics typed on the console. A script line
 * gets the werewolf's game settings as the numbers the compiler packs (tools/mwscript/codegen.py werewolf_settings:
 * GMST fWereWolf*); a typed line reads the same numbers from the compiled file (WERE, tools/mwscript/awms.py
 * werewolf_rows) and makes the same call (host_call AWF_BECOMEWEREWOLF / AWF_SETWEREWOLFACROBATICS: the form, its
 * stats and the kept own stats saved in AWWF, cleared by New Game). On an NPC by id-> BecomeWerewolf needs no settings
 * (the werewolf NPC list). Rules from OpenMW apps/openmw/mwscript/statsextensions.cpp OpSetWerewolf 1178-1188 and
 * OpSetWerewolfAcrobatics 1190-1199, mwmechanics/mechanicsmanagerimp.cpp setWerewolf 1880-1978 and
 * applyWerewolfAcrobatics 1980-1988 (read, not copied). Ten 4-byte reads per line, never in a frame of play --- */
#define CONSOLE_WERE_ROWS 10
static int were_settings(int32_t *rows){
    uint32_t off,n,bytes,i;unsigned char b[4];
    if(!AW_MwscriptActors() || !AW_MwvmSection("WERE",&off,&n,&bytes) || n<CONSOLE_WERE_ROWS)return 0;
    for(i=0;i<CONSOLE_WERE_ROWS;i++){
        if(actor_read(NULL,off+4u*i,b,4))return 0;
        rows[i]=(int32_t)(((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|b[3]);
    }
    return 1;
}
static void console_werewolf(int k,int who,int command,const char *target,char *answer,int capacity){
    aw_mwcell_t numbers[CONSOLE_WERE_ROWS],result;unsigned char strings[2]={0,0};int32_t rows[CONSOLE_WERE_ROWS];
    const char *name=AW_MwConsoleCommandName(command,NULL);unsigned long before=were_calls;int was=were.player,i,have;
    aw_actor_t *p;
    memset(rows,0,sizeof(rows));have=were_settings(rows);
    if(who==AW_MWVM_PLAYER && !have){
        Q_snprintf(answer,capacity,"%s: no werewolf settings in the compiled scripts (an older id1/mwscript.awm, or dbg mwscript off).\n",name);
        return;
    }
    memset(numbers,0,sizeof(numbers));result.i=0;
    if(command==AW_MWCON_BECOMEWEREWOLF){
        for(i=0;i<CONSOLE_WERE_ROWS-1;i++)numbers[i].i=rows[i];
        host_call(k,who,AWF_BECOMEWEREWOLF,numbers,have?CONSOLE_WERE_ROWS-1:0,strings,0,&result);
        if(who!=AW_MWVM_PLAYER)
            Q_snprintf(answer,capacity,"%s: %s %s.\n",name,target[0]?target:"the target",
                       were_calls!=before?"is a werewolf (IsWerewolf 1)":"not kept (no reference, or the 16 werewolf NPCs kept already)");
        else if(was)Q_snprintf(answer,capacity,"%s: the player is a werewolf already.\n",name);
        else Q_snprintf(answer,capacity,"%s: the player is a werewolf: the werewolf's attributes and skills from the game settings, "
                        "his own kept for UndoWerewolf, his equipped items taken off, the werewolf robe worn%s, his "
                        "temporary effects ended.\n",name,were_last.robe_worn?"":were_last.robe_added?
                        " (added, but its catalogue row cannot be worn: his own body stays)":
                        " (not in this game's data: his own body stays)");
        return;
    }
    numbers[0].i=rows[CONSOLE_WERE_ROWS-1];
    host_call(k,who,AWF_SETWEREWOLFACROBATICS,numbers,have?1:0,strings,0,&result);
    p=who==AW_MWVM_PLAYER?player_record():NULL;
    if(were_calls!=before && p)Q_snprintf(answer,capacity,"%s: the player's Acrobatics %d (fWereWolfAcrobatics).\n",name,(int)p->skill_base[20]);
    else Q_snprintf(answer,capacity,"%s: not kept (the player's alone are kept here).\n",name);
}
/* --- v0.0.68 (MW-CONSOLE-COMMANDS-62, CONSOLE-STARTSCRIPT-STOPSCRIPT-67): StartScript, StopScript and ScriptRunning
 * typed on the console. A script line names the global script by the row the compiler works out; a typed line names it
 * by its id, found by the id's name hash in the compiled file's SCRH section (script_row, the lookup a load finds a
 * saved script by: the section read for the line and freed after it) and checked against the row's own name. Then the
 * compiled line's work: the global instance started or stopped (AW_MwvmGlobalScriptSet, as dbg mwscript call
 * startscript ROW), or its running state read (AW_MwvmScriptRunning). Rules from OpenMW
 * apps/openmw/mwscript/miscextensions.cpp OpStartScript 144-162, OpScriptRunning 164-173, OpStopScript 175-195 (read,
 * not copied): a name with no script record is reported and changes nothing. A target given by id-> is not kept: the
 * compiled StartScript keeps none either. Peak 4 bytes a script row while the line runs (about 34 KB), nothing kept --- */
static int console_script_row(const char *id){
    char name[64];int s=id[0]?script_row(AW_LedgerNameHash(id),-1):-1;
    script_names_done();
    if(s>=0 && (!read_string(AW_MwvmScriptName(s),name,sizeof(name)) || !same_id(name,id)))s=-1;
    return s;
}
static void console_script(int command,const aw_mwcon_line_t *l,char *answer,int capacity){
    const char *name=AW_MwConsoleCommandName(command,NULL);char id[64];int s,was;
    if(!AW_MwvmScriptCount()){
        Q_snprintf(answer,capacity,"%s: the compiled scripts are not loaded (dbg mwscript on).\n",name);return;}
    if((s=console_script_row(l->arg[0]))<0){
        Q_snprintf(answer,capacity,"%s: no script \"%s\" in the compiled scripts.\n",name,l->arg[0]);return;}
    if(!read_string(AW_MwvmScriptName(s),id,sizeof(id)))Q_strncpy(id,(char *)l->arg[0],sizeof(id)-1);
    id[sizeof(id)-1]=0;
    was=AW_MwvmScriptRunning(s);
    if(command==AW_MWCON_SCRIPTRUNNING){Q_snprintf(answer,capacity,"%s %s -> %d\n",name,id,was);return;}
    if(!AW_MwvmGlobalScriptSet(s,command==AW_MWCON_STARTSCRIPT)){
        Q_snprintf(answer,capacity,"%s %s: not kept (the script cannot run here, or the script engine's tables are full).\n",
                   name,id);
        return;
    }
    AW_MwvmStateChanged();
    Q_snprintf(answer,capacity,"%s %s: %s (it was %s).\n",name,id,AW_MwvmScriptRunning(s)?"running":"stopped",
               was?"running":"stopped");
}
/* --- v0.0.68 (MW-CONSOLE-COMMANDS-62, family 4): PlaySound, PlaySoundVP, PlaySound3D, PlaySound3DVP, GetSoundPlaying,
 * StreamMusic and SayDone typed on the console. A script line names a sound or a music file by the row the compiler
 * works out (SNDS, MUSI); a typed line names it by its id or path, found among those rows by name (a string read a
 * row, the sounds the game's scripts name), and then the compiled line's host call plays it (host_sound,
 * host_sound_playing, host_music, host_say_done). StreamMusic of a file no script names: its soundtrack number by the
 * file's stem from the music catalogue (aw_music.c AW_MusicTrackByName, as dbg ost play finds it), played as a script's
 * StreamMusic plays it. Rules from OpenMW apps/openmw/mwscript/soundextensions.cpp OpSayDone 50-59, OpStreamMusic
 * 61-72, OpPlaySound 74-85, OpPlaySoundVP 87-104, OpPlaySound3D 106-120, OpPlaySoundVP3D 122-142, OpGetSoundPlaying
 * 160- (read, not copied). The loop forms need a script that keeps the loop going and stay planned. Disk reads only
 * while a line runs, nothing kept --- */
static int console_sound_row(const char *id){
    int k,n=AW_MwvmSoundCount();char s[64];
    for(k=0;k<n;k++)if(read_string(AW_MwvmSoundName(k),s,sizeof(s)) && same_id(s,id))return k;
    return -1;
}
static int console_music_row(const char *path){
    int k,n=AW_MwvmMusicCount();char s[128];
    for(k=0;k<n;k++)if(read_string(AW_MwvmMusicName(k),s,sizeof(s)) && same_id(s,path))return k;
    return -1;
}
/* HEART-OF-LORKHAN-LOOK-62 (aw_animkit.c over_sounds): an actor's animation 'sound: ID' key, played once at E (rule from
 * OpenMW 0.53 character.cpp handleTextKey: playSound3D of the SOUN record ID at the actor, at volume 1 with the record's
 * own volume and hearing distance; read, not copied), as a script's one-shot PlaySound3D plays (host_sound). The row is
 * found by its id among the SNDS rows (the sounds the game's scripts name and the actors' animation keys the compiler
 * interns: tools/mwscript/objectsound.py ACTOR_KEY_SOUNDS), the last few found kept (a key plays at a group's start, in
 * a frame). 0: no such row or no converted file. Declared here and in aw_animkit.c (aw_mwhost.h is keyed by the script
 * stage). */
#define KEY_SOUNDS 8
static struct {char id[32];int row;} key_sound[KEY_SOUNDS];
static int key_sound_next;
int AW_MwscriptKeySound(edict_t *e,const char *id);
int AW_MwscriptKeySound(edict_t *e,const char *id){
    unsigned char hash[8];int centis,vol,near_units,far_units,row=-1,k;sfx_t *s;float gain,attenuation;
    if(!e || e->free || !id || !*id || strlen(id)>=sizeof(key_sound[0].id) || !AW_MwvmScriptCount())return 0;
    for(k=0;k<KEY_SOUNDS;k++)if(key_sound[k].id[0] && same_id(key_sound[k].id,id)){row=key_sound[k].row;break;}
    if(k==KEY_SOUNDS){
        row=console_sound_row(id);
        strcpy(key_sound[key_sound_next].id,id);key_sound[key_sound_next].row=row;
        key_sound_next=(key_sound_next+1)%KEY_SOUNDS;
    }
    if(row<0 || !AW_MwvmSound(row,hash,&centis,&vol,&near_units,&far_units) || !(s=pool_sound(hash)))return 0;
    gain=vol/255.0f;
    if(gain>1)gain=1;
    attenuation=far_units<=0?0:1000.0f/((float)far_units*0.25f);
    S_StartSound(NUM_FOR_EDICT(e),CHAN_SCRIPT,s,e->v.origin,gain,attenuation);
    return 1;
}
/* PLAYER-LIGHT-WATER-SOUND-73: "torch out" when the water puts out the player's held light (aw_inventory.c
 * inv_light_frame through aw_inventory_light_out_sound), as OpenMW 0.53 mwmechanics/actors.cpp updateEquippedLight
 * 1142-1145 plays it for the player alone: playSound on the listener (no place, no falloff), at volume 1 with the
 * record's own volume (read, not copied). The row is the one tools/mwscript/objectsound.py ENGINE_SOUNDS interns in
 * SNDS, found by its id once and kept; channel 0 never cuts another of the player's sounds. No row or no converted
 * file: a sound not played (aw_mwscript_status). */
static int light_out_row=-2;
static void light_out_sound(void){
    unsigned char hash[8];int centis,vol,near_units,far_units;sfx_t *s;float gain;
    if(!AW_MwvmScriptCount()){sounds_missed++;return;}
    if(light_out_row==-2)light_out_row=console_sound_row("torch out");
    if(light_out_row<0 || !AW_MwvmSound(light_out_row,hash,&centis,&vol,&near_units,&far_units) || !(s=pool_sound(hash))){
        sounds_missed++;return;}
    (void)centis;(void)near_units;(void)far_units;
    gain=vol/255.0f;
    if(gain>1)gain=1;
    S_StartSound(cl.viewentity,0,s,r_origin,gain,0);
    sounds_played++;
}
/* SOUND PARITY (DBG-WINDOW-TARGETS-73, aw_inventory.h aw_worldui_sound): the inventory window's sound by its SOUN id
 * (an item's up or down sound, Menu Click), as OpenMW 0.51's WindowManager::playSound and an ActionEquip's sound on the
 * player: on the listener at the record's volume, channel 0 (never cuts another of the player's sounds), as
 * light_out_sound. The row is the one the script stage interned by its id (tools/mwscript/objectsound.py ENGINE_SOUNDS),
 * the last few ids found kept (a linear search of the sound table at most once per new id). 1 played, 0 not. */
#define UI_SOUND_IDS 8
static struct {char id[32];int row;} ui_sound_ids[UI_SOUND_IDS];static int ui_sound_next;
static int ui_sound(const char *id){
    unsigned char hash[8];int i,row=-1,centis,vol,near_units,far_units;sfx_t *s;float gain;
    if(!id || !*id || !AW_MwvmScriptCount()){sounds_missed++;return 0;}
    for(i=0;i<UI_SOUND_IDS;i++)if(ui_sound_ids[i].id[0] && same_id(ui_sound_ids[i].id,id)){row=ui_sound_ids[i].row;break;}
    if(i==UI_SOUND_IDS){
        row=console_sound_row(id);
        Q_strcpy_bounded(ui_sound_ids[ui_sound_next].id,id,sizeof(ui_sound_ids[0].id));ui_sound_ids[ui_sound_next].row=row;
        ui_sound_next=(ui_sound_next+1)%UI_SOUND_IDS;
    }
    if(row<0 || !AW_MwvmSound(row,hash,&centis,&vol,&near_units,&far_units) || !(s=pool_sound(hash))){
        sounds_missed++;return 0;}
    (void)centis;(void)near_units;(void)far_units;
    gain=vol/255.0f;
    if(gain>1)gain=1;
    S_StartSound(cl.viewentity,0,s,r_origin,gain,0);
    sounds_played++;
    return 1;
}
/* PICKPROBE-HELD-MODEL-70 (aw_hand_models.h aw_hands_item_sound): the weapon or the lockpick or probe in the right hand
 * readied (UP 1) or put away (0) plays its up or down sound through the same player; nothing for the fists or a spell;
 * the werewolf's claws readied play a WolfEquip (below, WEREWOLF-PLAYER-NO-ATTACK-73). */
const char *AW_InventoryReadySound(const aw_inventory_item_t *it,int up);   /* aw_inventory.c; not in aw_inventory.h */
/* WEREWOLF-PLAYER-NO-ATTACK-73 (v0.0.74; aw_combat_were.h aw_combat_wolf_sound): the werewolf's own sounds. OpenMW 0.51
 * (read, not copied) picks a SOUN record at random among the ids that start with a prefix (mwworld/store.cpp
 * searchRandom 152-170): WolfEquip when the claws are readied (mwmechanics/character.cpp 1483-1491), WolfSwing in place
 * of the swish (playSwishSound 3068-3087), WolfHit on a blow that connected (combat.cpp getHandToHandDamage 516-523),
 * WolfRun looped while the player runs with the claws put away (character.cpp 2516-2544). The rows are the ones the
 * script stage interned (tools/mwscript/objectsound.py WEREWOLF_SOUNDS: Bloodmoon's WolfEquip1-5, WolfSwing and
 * WolfSwing1-3, WolfHit1-3, WolfRun), found by their prefix in one pass of the sound table at the first one asked and
 * kept (88 bytes); a game without them plays none (the swing keeps its swish). Played on the listener at the record's
 * volume as ui_sound plays (channel 0, never cutting another of the player's sounds); the run on its own channel, so it
 * can be stopped. Before v0.0.74 the werewolf made no sound of its own. */
#define WOLF_PREFIXES 4
#define WOLF_ROWS 5
#define CHAN_WOLF_RUN 6
static const char *const wolf_prefix[WOLF_PREFIXES]={"WolfEquip","WolfSwing","WolfHit","WolfRun"};
static struct {int count,row[WOLF_ROWS];} wolf_rows[WOLF_PREFIXES];
static int wolf_rows_of=-1;                   /* the sound table's size they were found in; -1 not looked yet */
static unsigned long wolf_roll=0x2545f491UL;  /* the pick's own roll: no fight or script draws from it */
static double wolf_run_until;                 /* the WolfRun playing now ends then (realtime); 0 none playing */
static int wolf_row(const char *prefix){
    int k,j,i,n,len;char s[64];
    if(!AW_MwvmScriptCount())return -1;
    for(k=0;k<WOLF_PREFIXES && Q_strcasecmp((char *)wolf_prefix[k],(char *)prefix);k++);
    if(k==WOLF_PREFIXES)return -1;
    if(wolf_rows_of!=(n=AW_MwvmSoundCount())){
        memset(wolf_rows,0,sizeof(wolf_rows));wolf_rows_of=n;
        for(j=0;j<n;j++)
            if(read_string(AW_MwvmSoundName(j),s,sizeof(s)))
                for(i=0;i<WOLF_PREFIXES;i++){
                    len=(int)strlen(wolf_prefix[i]);
                    if(!Q_strncasecmp(s,(char *)wolf_prefix[i],len) && wolf_rows[i].count<WOLF_ROWS)
                        wolf_rows[i].row[wolf_rows[i].count++]=j;
                }
    }
    if(!wolf_rows[k].count)return -1;
    wolf_roll^=(wolf_roll<<13)&0xffffffffUL;wolf_roll^=wolf_roll>>17;wolf_roll^=(wolf_roll<<5)&0xffffffffUL;
    return wolf_rows[k].row[(wolf_roll>>8)%(unsigned long)wolf_rows[k].count];
}
/* the row on the listener on CHANNEL at the record's volume; SECONDS its length. 1 played. */
static int wolf_play(int row,int channel,double *seconds){
    unsigned char hash[8];int centis,vol,near_units,far_units;sfx_t *s;float gain;
    if(row<0 || !AW_MwvmSound(row,hash,&centis,&vol,&near_units,&far_units) || !(s=pool_sound(hash))){
        sounds_missed++;return 0;}
    (void)near_units;(void)far_units;
    gain=vol/255.0f;
    if(gain>1)gain=1;
    S_StartSound(cl.viewentity,channel,s,r_origin,gain,0);
    if(seconds)*seconds=centis>0?centis/100.0:1.0;
    sounds_played++;wolf_sounds_played++;
    return 1;
}
static int wolf_sound(const char *prefix){wolf_sounds_asked++;return wolf_play(wolf_row(prefix),0,NULL);}
/* WolfRun (character.cpp 2516-2544, the player only): WANT is the move's rule (aw_move.c AW_MoveWolfRun: moving, running,
 * not sneaking, not swimming, the claws put away, alive, not down, in the form) while the game runs; the record replayed
 * as each play ends (the original loops it), stopped at once when the rule ends. */
static void wolf_run_tick(int want){
    double seconds;
    if(!want){
        if(wolf_run_until>0){S_StopSound(cl.viewentity,CHAN_WOLF_RUN);wolf_run_until=0;}
        return;
    }
    if(realtime<wolf_run_until)return;   /* still playing */
    wolf_sounds_asked++;
    wolf_run_until=realtime+(wolf_play(wolf_row("WolfRun"),CHAN_WOLF_RUN,&seconds)?seconds:1.0);   /* none: asked again in 1 s */
}
static void hands_item_sound(int up){
    extern int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out);   /* aw_inventory.c: a loadout's, else his own */
    aw_inventory_item_t it;const char *id;
    /* WEREWOLF-PLAYER-NO-ATTACK-73: the claws readied (the hand-to-hand weapon type taken in the form) play a WolfEquip;
     * put away, nothing (character.cpp 1483-1491) */
    if(aw_move_werewolf){
        if(up)Con_DPrintf("Hands: WolfEquip %s\n",wolf_sound("WolfEquip")?"played":"not played (not in this build's sound table)");
        return;
    }
    if(!AW_InventoryHeldItem(AW_SLOT_RIGHT,&it) || !(id=AW_InventoryReadySound(&it,up)))return;
    Con_DPrintf("Hands: %s %s\n",id,ui_sound(id)?"played":"not played (not in this build's sound table)");
}
static void console_sound(int k,int who,edict_t *e,int command,const aw_mwcon_line_t *l,char *answer,int capacity){
    const char *name=AW_MwConsoleCommandName(command,NULL);int row,i,track,playing,entity;float gain=1,pitch=1;
    if(!AW_MwvmScriptCount()){
        Q_snprintf(answer,capacity,"%s: the compiled scripts are not loaded (dbg mwscript on).\n",name);return;}
    if(command==AW_MWCON_SAYDONE){Q_snprintf(answer,capacity,"%s -> %d\n",name,host_say_done(k,who));return;}
    if(command==AW_MWCON_STREAMMUSIC){
        if((row=console_music_row(l->arg[0]))>=0){host_music(row);track=AW_MwvmMusic(row);}
        else if((track=AW_MusicTrackByName(l->arg[0]))>=0)AW_MusicScriptTrack(track);
        if(track<0)Q_snprintf(answer,capacity,"%s: no soundtrack file \"%s\" (the music catalogue's names: dbg ost play).\n",name,l->arg[0]);
        else Q_snprintf(answer,capacity,"%s %s: soundtrack %02d once, then the playlist.\n",name,l->arg[0],track);
        return;
    }
    if((row=console_sound_row(l->arg[0]))<0){
        Q_snprintf(answer,capacity,"%s: no sound \"%s\" among the %d the game's scripts name.\n",name,l->arg[0],AW_MwvmSoundCount());
        return;
    }
    if(command==AW_MWCON_GETSOUNDPLAYING){
        /* the target's sound by its own instance or its entity (a scratch instance is the console line's own) */
        entity=e?NUM_FOR_EDICT(e):0;playing=host_sound_playing(k,who,row);
        for(i=0;i<LOOPS && !playing;i++)
            if(loops[i].used && loops[i].sound==row && entity>0 && loops[i].entity==entity && realtime<loops[i].until)playing=1;
        Q_snprintf(answer,capacity,"%s %s -> %d\n",name,l->arg[0],playing);
        return;
    }
    if(command==AW_MWCON_PLAYSOUNDVP || command==AW_MWCON_PLAYSOUND3DVP){
        gain=console_number(l->arg[1]);pitch=console_number(l->arg[2]);}
    host_sound(k,who,row,command==AW_MWCON_PLAYSOUND || command==AW_MWCON_PLAYSOUNDVP?AW_MWSND_2D:AW_MWSND_3D,gain,pitch);
    Q_snprintf(answer,capacity,"%s %s: sound row %d played%s.\n",name,l->arg[0],row,
               command==AW_MWCON_PLAYSOUND || command==AW_MWCON_PLAYSOUNDVP?"":" at the target");
}
/* --- v0.0.68 (MW-CONSOLE-COMMANDS-62): the placing family typed. PlaceAtPC and PlaceAtMe ID COUNT DISTANCE DIRECTION,
 * PlaceItem ID X Y Z ZROT: the object is found among the PLAC rows (the objects the game's Place calls name, the row's
 * own id checked; dbg mwscript call placeatpc finds it the same way), then the compiled line's host call (place_call).
 * PlaceAtMe places at the target given by id->, else at the player. A count below 0 or a direction outside 0..3 is
 * refused and nothing is placed. An object no Place call names is answered, nothing placed (any record: work item
 * CONSOLE-PLACE-ANY-RECORD-68). PlaceItemCell: console_cell_line below (its cell from the cell table). Rules from
 * OpenMW apps/openmw/mwscript/transformationextensions.cpp OpPlaceItem 541-585, OpPlaceAt 587-625 (read, not copied).
 * Nothing kept: the rows are the resident PLAC section --- */
static int place_row_named(const char *id){
    uint32_t off,rows,bytes,row;char s[64];
    if(!resident || !id || !AW_MwvmSection("PLAC",&off,&rows,&bytes) || off+bytes>resident_bytes || 12ul*rows>bytes)
        return -1;
    for(row=0;row<rows;row++){
        const unsigned char *p=resident+off+12*row;
        if(read_string((p[0]<<8)|p[1],s,sizeof(s)) && same_id(s,id))return (int)row;
    }
    return -1;
}
static void console_place(int k,int who,int command,const aw_mwcon_line_t *l,char *answer,int capacity){
    const char *name=AW_MwConsoleCommandName(command,NULL);aw_mwcell_t numbers[5],result;unsigned char strings[2];
    unsigned long before=places,refused=places_refused;place_row_t r;int row,i,count,direction;
    if(!AW_MwvmScriptCount()){
        Q_snprintf(answer,capacity,"%s: the compiled scripts are not loaded (dbg mwscript on).\n",name);return;}
    if((row=place_row_named(l->arg[0]))<0){
        Q_snprintf(answer,capacity,"%s: no object \"%s\" among those the game's Place calls name.\n",name,l->arg[0]);return;}
    if(!place_row(row,&r)){Q_snprintf(answer,capacity,"%s: %s (row %d) cannot be made yet.\n",name,l->arg[0],row);return;}
    memset(numbers,0,sizeof(numbers));result.i=0;
    console_texts[0]=l->arg[0];strings[0]=CONSOLE_STRING>>8;strings[1]=CONSOLE_STRING&255;
    if(command==AW_MWCON_PLACEITEM){
        for(i=0;i<4;i++)numbers[i].f=console_number(l->arg[i+1]);
        numbers[4].i=row;
        host_call(k,who,AWF_PLACEITEM,numbers,5,strings,1,&result);
    }else{
        count=(int)console_number(l->arg[1]);direction=(int)console_number(l->arg[3]);
        if(count<0 || direction<0 || direction>3){
            Q_snprintf(answer,capacity,"%s: the count is 0 or more; the direction 0 front, 1 back, 2 left, 3 right.\n",name);
            return;
        }
        numbers[0].i=count;numbers[1].f=console_number(l->arg[2]);numbers[2].i=direction;numbers[3].i=row;
        host_call(k,who,command==AW_MWCON_PLACEATPC?AWF_PLACEATPC:AWF_PLACEATME,numbers,4,strings,1,&result);
    }
    Q_snprintf(answer,capacity,"%s %s (row %d): %lu made%s.\n",name,l->arg[0],row,places-before,
               places_refused>refused?", the rest refused (aw_mwscript_status)":"");
}
/* --- v0.0.68 (MW-CONSOLE-COMMANDS-62, family 6): the spells, the effects, the items and the topics typed.
 * RemoveSpellEffects, ExplodeSpell and GetSpellEffects SPELL: the spell's ASPT row by its id (the lookup AddSpell takes);
 * HasItemEquipped ITEM: the item's AITM row; Drop ITEM COUNT: the AITM row and the item's PLAC row (the items the game's
 * Drop and Place calls name); GetEffect EFFECT: the effect's number, a typed game setting id (with or without sEffect)
 * found in the compiled file's effect table (EFFN: the compiler's own) or a whole number, as OpenMW takes it; AddTopic
 * TOPIC: the topic's TOPC row by its name hash (the saved topics' table) and its own name; Cast SPELL TARGET: by the
 * player the spell is selected (OpenMW: the player only selects it), by anything else it is cast on the target, found
 * as the player or by its id. Then each the compiled line's host call. Rules from OpenMW apps/openmw/mwscript/
 * statsextensions.cpp OpRemoveSpellEffects 556-569; miscextensions.cpp OpGetEffect 562-601, OpDrop 666-754,
 * OpGetSpellEffects 835-, OpCast 1260-1307, OpExplodeSpell 1310-; containerextensions.cpp OpHasItemEquipped 427-;
 * dialogueextensions.cpp OpAddTopic 118-135 (read, not copied). Disk reads only while a line runs; nothing kept --- */
#define CONSOLE_EFFECTS 143
static int console_effect(const char *typed){
    uint32_t off,rows,bytes,i;unsigned char b[2*CONSOLE_EFFECTS];char s[48];const char *name=typed;long v;
    if(typed[0]!='-' && console_whole(typed)){v=atol(typed);return v<=32767?(int)v:-1;}
    if(!Q_strncasecmp((char *)name,"seffect",7))name+=7;
    if(!AW_MwscriptActors() || !AW_MwvmSection("EFFN",&off,&rows,&bytes) || !rows || rows>CONSOLE_EFFECTS ||
       actor_read(NULL,off,b,2u*rows))return -1;
    for(i=0;i<rows;i++)if(read_string((b[2*i]<<8)|b[2*i+1],s,sizeof(s))>0 && same_id(s,name))return (int)i;
    return -1;
}
static int console_topic(const char *name){
    const uint32_t *h;uint32_t key,off,rows,bytes;unsigned char b[2];char s[96];int i;
    if(!AW_MwscriptActors() || !(h=topic_hash_table()) || !AW_MwvmSection("TOPC",&off,&rows,&bytes) ||
       (int)rows!=topic_rows)return -1;
    key=topic_key(AW_DialNameHash(name,(int)strlen(name)));
    for(i=0;i<topic_rows;i++)
        if(h[i]==key && !actor_read(NULL,off+2u*(uint32_t)i,b,2) && read_string((b[0]<<8)|b[1],s,sizeof(s))>0 &&
           same_id(s,name))return i;
    return -1;
}
static void console_spells(int k,int who,int command,const aw_mwcon_line_t *l,char *answer,int capacity){
    const char *name=AW_MwConsoleCommandName(command,NULL);aw_mwcell_t numbers[3],result;unsigned char strings[4];
    int row,n,item,plac;place_row_t r;unsigned long before,missed;
    if(!AW_MwvmScriptCount()){
        Q_snprintf(answer,capacity,"%s: the compiled scripts are not loaded (dbg mwscript on).\n",name);return;}
    memset(numbers,0,sizeof(numbers));memset(strings,0,sizeof(strings));result.i=0;
    console_texts[0]=l->arg[0];strings[0]=CONSOLE_STRING>>8;strings[1]=CONSOLE_STRING&255;
    if(command==AW_MWCON_GETEFFECT){
        if((n=console_effect(l->arg[0]))<0){
            Q_snprintf(answer,capacity,"%s %s -> 0 (no such effect: a game setting id as sEffectPoison, or a number)\n",
                       name,l->arg[0]);return;}
        numbers[0].i=n;host_call(k,who,AWF_GETEFFECT,numbers,1,strings,0,&result);
        Q_snprintf(answer,capacity,"%s %s -> %d\n",name,l->arg[0],(int)result.i);return;
    }
    if(command==AW_MWCON_ADDTOPIC){
        if((row=console_topic(l->arg[0]))<0){
            Q_snprintf(answer,capacity,"%s: no topic \"%s\"; nothing added.\n",name,l->arg[0]);return;}
        numbers[0].i=row;n=host_call(k,who,AWF_ADDTOPIC,numbers,1,strings,0,&result);
        Q_snprintf(answer,capacity,"%s %s: %s.\n",name,l->arg[0],n?"known":"not kept (no topic table)");return;
    }
    if(command==AW_MWCON_HASITEMEQUIPPED || command==AW_MWCON_DROP){
        if((item=console_item_row(l->arg[0]))<0){Q_snprintf(answer,capacity,"%s: no such item id: %s\n",name,l->arg[0]);return;}
        numbers[0].i=item;
        if(command==AW_MWCON_HASITEMEQUIPPED){
            host_call(k,who,AWF_HASITEMEQUIPPED,numbers,1,strings,1,&result);
            Q_snprintf(answer,capacity,"%s %s -> %d\n",name,l->arg[0],(int)result.i);return;
        }
        if((n=(int)console_number(l->arg[1]))<0){Q_snprintf(answer,capacity,"%s: the count is 0 or more.\n",name);return;}
        if(!n)return;                                  /* OpenMW: nothing to do */
        if((plac=place_row_named(l->arg[0]))<0 || !place_row(plac,&r) || r.kind!=PLACE_ITEM){
            Q_snprintf(answer,capacity,"%s: %s is not among the items the game's Drop and Place calls name.\n",name,
                       l->arg[0]);return;}
        before=places;numbers[0].i=n;numbers[1].i=item;numbers[2].i=plac;
        host_call(k,who,AWF_DROP,numbers,3,strings,1,&result);
        Q_snprintf(answer,capacity,"%s %s: %lu on the ground.\n",name,l->arg[0],places-before);return;
    }
    if((row=console_spell_row(l->arg[0]))<0){Q_snprintf(answer,capacity,"%s: no such spell id: %s\n",name,l->arg[0]);return;}
    numbers[0].i=row;
    if(command==AW_MWCON_CAST){
        if(who==AW_MWVM_PLAYER){
            AW_CastSelect(0,row);
            Q_snprintf(answer,capacity,"%s %s: selected (the player's Cast selects the spell).\n",name,l->arg[0]);return;}
        console_texts[1]=l->arg[1];strings[2]=(CONSOLE_STRING+1)>>8;strings[3]=(CONSOLE_STRING+1)&255;
        /* the target: the player, else no object row (one past the last): the host finds it by its id */
        numbers[1].i=Q_strcasecmp((char *)l->arg[1],"player")?AW_MwvmObjectCount():AW_MWVM_PLAYER;
        before=casts_on;missed=casts_missed;
        host_call(k,who,AWF_CAST,numbers,2,strings,2,&result);
        console_texts[1]=NULL;
        Q_snprintf(answer,capacity,"%s %s on %s: %s.\n",name,l->arg[0],l->arg[1],casts_on>before?"cast":
                   casts_missed>missed?"not cast (no such target here, or a spell with no effects)":"nothing");
        return;
    }
    if(command==AW_MWCON_GETSPELLEFFECTS){
        host_call(k,who,AWF_GETSPELLEFFECTS,numbers,1,strings,1,&result);
        Q_snprintf(answer,capacity,"%s %s -> %d\n",name,l->arg[0],(int)result.i);return;
    }
    before=explodes;
    host_call(k,who,command==AW_MWCON_EXPLODESPELL?AWF_EXPLODESPELL:AWF_REMOVESPELLEFFECTS,numbers,1,strings,
              command==AW_MWCON_EXPLODESPELL?0:1,&result);
    if(command==AW_MWCON_EXPLODESPELL)
        Q_snprintf(answer,capacity,"%s %s: %s.\n",name,l->arg[0],explodes>before?"exploded":"nothing (no effects here)");
}
/* --- v0.0.68 (MW-CONSOLE-COMMANDS-62, the cell table): PositionCell X Y Z ZROT CELL, PlaceItemCell ID CELL X Y Z ZROT,
 * AIFollowCell and AIEscortCell TARGET CELL DURATION X Y Z, GetPCCell CELL typed. The cell is found by its name in the
 * compiled file's cell table (CELN, tools/mwscript/awms.py cell_rows: a binary search on disk, about a dozen reads of 24
 * bytes and the name), worked out by the compiler's own rules (aw_mwconsole.c AW_MwConsoleCellMove: the room's number
 * and map, its recentring, a presented district's move), then the call the compiled line makes: the player's move
 * (host_player_move), position_cell, place_call, ai_package. GetPCCell compares the name of the player's cell (the room's
 * by its number, an exterior cell's in CELG: OpenMW's getCellName) with the typed start, any case. Rules from OpenMW
 * apps/openmw/mwscript/transformationextensions.cpp OpPositionCell 373-, OpPlaceItemCell 499-; aiextensions.cpp
 * OpAiFollowCell, OpAiEscortCell; cellextensions.cpp OpGetPCCell 159-179 (read, not copied). Nothing kept. --- */
static int cells_read(void *user,unsigned long offset,unsigned char *out,unsigned long bytes){
    (void)user;return !actor_read(NULL,(uint32_t)offset,out,(uint32_t)bytes);}
static int cells_string(void *user,int index,char *out,int capacity){(void)user;return read_string(index,out,capacity);}
static int console_cells(aw_mwcon_cells_t *t){
    uint32_t off,rows,bytes;
    memset(t,0,sizeof(*t));t->read=cells_read;t->string=cells_string;
    if(!AW_MwscriptActors())return 0;
    if(AW_MwvmSection("CELN",&off,&rows,&bytes) && (uint32_t)AW_MWCON_CELL_BYTES*rows<=bytes){t->celn=off;t->celn_rows=rows;}
    if(AW_MwvmSection("CELG",&off,&rows,&bytes) && 4u*rows<=bytes){t->celg=off;t->celg_rows=rows;}
    return t->celn_rows>0;
}
static void console_cell_line(int k,int who,int command,const aw_mwcon_line_t *l,char *answer,int capacity){
    static aw_mwcon_cells_t t;
    const char *name=AW_MwConsoleCommandName(command,NULL),*cell;aw_mwcon_cell_t row;place_row_t r;
    aw_mwcell_t numbers[7],result;unsigned char strings[4];float in[4],at[3],yaw;char s[AW_MWCON_TEXT];
    int found,move,kind,number,verb,i,x,y,where,plac=-1;unsigned long before,refused,away;
    if(!AW_MwvmScriptCount()){Q_snprintf(answer,capacity,"%s: the compiled scripts are not loaded (dbg mwscript on).\n",name);return;}
    if(!console_cells(&t)){
        Q_snprintf(answer,capacity,"%s: no cell table in the compiled scripts (an older id1/mwscript.awm).\n",name);return;}
    if(command==AW_MWCON_GETPCCELL){
        where=host_player_cell(&x,&y);
        if(where==2)found=AW_MwConsoleCellRoomName(&t,x,s,sizeof(s));
        else if(where==1)found=AW_MwConsoleCellGridName(&t,x,y,s,sizeof(s));
        else found=0;
        if(!found){Q_snprintf(answer,capacity,"%s %s -> 0 (the player's cell is not in the cell table)\n",name,l->arg[0]);return;}
        Q_snprintf(answer,capacity,"%s %s -> %d (the player's cell: %s)\n",name,l->arg[0],AW_MwConsoleCellMatches(l->arg[0],s),s);
        return;
    }
    memset(numbers,0,sizeof(numbers));memset(strings,0,sizeof(strings));result.i=0;
    if(command==AW_MWCON_POSITIONCELL){cell=l->arg[4];for(i=0;i<4;i++)in[i]=console_number(l->arg[i]);}
    else if(command==AW_MWCON_PLACEITEMCELL){cell=l->arg[1];for(i=0;i<4;i++)in[i]=console_number(l->arg[2+i]);}
    else{cell=l->arg[1];for(i=0;i<3;i++)in[i]=console_number(l->arg[3+i]);in[3]=0;}
    if((found=AW_MwConsoleCellFind(&t,cell,&row))<0){
        Q_snprintf(answer,capacity,"%s: the cell table could not be read.\n",name);return;}
    if(command==AW_MWCON_PLACEITEMCELL){
        if((plac=place_row_named(l->arg[0]))<0){
            Q_snprintf(answer,capacity,"%s: no object \"%s\" among those the game's Place calls name.\n",name,l->arg[0]);return;}
        if(!place_row(plac,&r)){Q_snprintf(answer,capacity,"%s: %s (row %d) cannot be made yet.\n",name,l->arg[0],plac);return;}
        verb=r.kind==PLACE_ITEM?AW_MWCON_CELL_PLACE_ITEM:AW_MWCON_CELL_PLACE_ACTOR;
    }else if(command==AW_MWCON_POSITIONCELL)verb=who==AW_MWVM_PLAYER?AW_MWCON_CELL_PLAYER:AW_MWCON_CELL_ACTOR;
    else verb=command==AW_MWCON_AIFOLLOWCELL?AW_MWCON_CELL_FOLLOW:AW_MWCON_CELL_ESCORT;
    move=AW_MwConsoleCellMove(verb,found,&row,in,at,&yaw,&kind,&number);
    if(move<0){Q_snprintf(answer,capacity,"%s: \"%s\" has no room map in this image; nothing moved.\n",name,cell);return;}
    if(!move){Q_snprintf(answer,capacity,"%s: no cell \"%s\" in the game; nothing done (as OpenMW).\n",name,cell);return;}
    if(verb==AW_MWCON_CELL_PLAYER){
        i=host_player_move(k,kind,kind==AWM_MOVE_ROOM?row.map:-1,at,yaw);
        Q_snprintf(answer,capacity,"%s: %s %s.\n",name,i?"to":"not possible here (a load under way, or the story's hold), not to",cell);
        return;
    }
    for(i=0;i<3;i++)numbers[i].f=at[i];
    numbers[3].f=yaw;numbers[4].i=kind;numbers[5].i=number;
    console_texts[0]=l->arg[0];strings[0]=CONSOLE_STRING>>8;strings[1]=CONSOLE_STRING&255;
    console_texts[1]=cell;strings[2]=(CONSOLE_STRING+1)>>8;strings[3]=(CONSOLE_STRING+1)&255;
    if(command==AW_MWCON_POSITIONCELL){
        before=poscells;refused=poscells_refused;
        host_call(k,who,AWF_POSITIONCELL,numbers,6,strings+2,1,&result);
        Q_snprintf(answer,capacity,"%s: %s %s.\n",name,poscells>before?"moved to":poscells_refused>refused?
                   "not moved (no actor or reference to keep it by, or a room it has no way into) to":"nothing for",cell);
    }else if(command==AW_MWCON_PLACEITEMCELL){
        numbers[6].i=plac;before=places;away=places_away;refused=places_refused;
        host_call(k,who,AWF_PLACEITEMCELL,numbers,7,strings,2,&result);
        Q_snprintf(answer,capacity,"%s %s in %s: %lu made here, %lu kept for that place%s.\n",name,l->arg[0],cell,
                   places-before-(places_away-away),places_away-away,places_refused>refused?", refused (aw_mwscript_status)":"");
    }else{
        /* the compiled line's carried form: duration, x y z, kind, the room's number; the target and the cell */
        numbers[0].f=console_number(l->arg[2]);for(i=0;i<3;i++)numbers[1+i].f=at[i];
        numbers[4].i=kind;numbers[5].i=number;
        before=command==AW_MWCON_AIFOLLOWCELL?cell_follows:escorts;
        host_call(k,who,command==AW_MWCON_AIFOLLOWCELL?AWF_AIFOLLOWCELL:AWF_AIESCORTCELL,numbers,6,strings,2,&result);
        Q_snprintf(answer,capacity,"%s %s %s: %s.\n",name,l->arg[0],cell,
                   (command==AW_MWCON_AIFOLLOWCELL?cell_follows:escorts)>before?"the package starts":
                   "refused (the target is no actor here, or the one to follow is not here)");
    }
    console_texts[0]=console_texts[1]=NULL;
}
static int console_command(const char *target,int command,const aw_mwcon_line_t *l,char *answer,int capacity){
    int k,who,row,n,i;edict_t *e;aw_mwcell_t numbers[6],result;unsigned char strings[4];int32_t values[13];
    const char *name=AW_MwConsoleCommandName(command,NULL);
    if(!console_begin(target,&k,&who,&e))return 0;
    result.i=0;memset(numbers,0,sizeof(numbers));memset(strings,0,sizeof(strings));
    switch(command){
    case AW_MWCON_ADDITEM:case AW_MWCON_REMOVEITEM:case AW_MWCON_GETITEMCOUNT:
        n=l->args>1?(int)console_number(l->arg[1]):1;
        if(who==AW_MWVM_PLAYER && command==AW_MWCON_ADDITEM && (row=console_item_row(l->arg[0]))<0){
            /* an item no actor carries and no script names: the player's inventory by its id (dbg give's own call) */
            int given;
            AW_TX_CAUSE(("the console's AddItem %d %s",n,l->arg[0]));   /* DBG-GOLD-TRANSACTION-LOG-75 */
            given=AW_InventoryGive(l->arg[0],n);
            AW_TX_CAUSE_END();
            if(given)Q_snprintf(answer,capacity,"%s: %d %s given.\n",name,n,l->arg[0]);
            else Q_snprintf(answer,capacity,"%s: no such item id: %s\n",name,l->arg[0]);
            break;
        }
        if(who==AW_MWVM_PLAYER && command!=AW_MWCON_ADDITEM && (row=console_item_row(l->arg[0]))<0){
            /* CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66: the same item the other way: RemoveItem and GetItemCount on the
             * player's inventory by its catalogue id (an item no script names and no actor carries: the census iron
             * dagger could not be counted, the debug robe of dbg give werewolfrobe could not be taken away); RemoveItem
             * takes at most what he carries and takes the last one off first (OpenMW 0.51 containerstore.cpp remove: an
             * equipped item is unequipped when it goes) */
            aw_inventory_item_t it;long have;
            if(!AW_InventoryRead(l->arg[0],&it)){Q_snprintf(answer,capacity,"%s: no such item id: %s\n",name,l->arg[0]);break;}
            have=(long)AW_StateGet(&aw_state,AW_ITEM,it.id);
            if(command==AW_MWCON_REMOVEITEM && have>0 && n>0){
                int take=n<have?n:(int)have;
                if(take>=have)AW_InventoryUnequip(&aw_state,it.id);
                AW_TX_CAUSE(("the console's RemoveItem %d %s",take,it.id));   /* DBG-GOLD-TRANSACTION-LOG-75 */
                if(AW_ItemAdd(&aw_state,it.id,-take))have-=take;
                AW_TX_CAUSE_END();
            }
            Q_snprintf(answer,capacity,"%s %s -> %ld\n",name,l->arg[0],have);
            break;
        }
        if((row=console_item_row(l->arg[0]))<0){Q_snprintf(answer,capacity,"%s: no such item id: %s\n",name,l->arg[0]);break;}
        n=(int)host_item(k,who,command==AW_MWCON_ADDITEM?1:command==AW_MWCON_REMOVEITEM?2:0,row,n);
        Q_snprintf(answer,capacity,"%s %s -> %d\n",name,l->arg[0],n);
        break;
    case AW_MWCON_EQUIP:{
        /* CONSOLE-EQUIP-SKIPS-ONPCEQUIP-66 (OpenMW 0.51 mwscript/containerextensions.cpp OpEquip 308-352: the player's
         * Equip is the inventory window's use of the item, WindowManager::useItem with force set; mwgui/
         * inventorywindow.cpp useItem 610-703): the item's script around the equipping, as the window's E: its
         * PCSkipEquip 1 takes it (OnPCEquip 1, nothing worn); else OnPCEquip 0, the item worn with its up sound (the
         * ActionEquip's, played with force set: mwworld/action.cpp execute 29-31), then OnPCEquip 1. Before, the line
         * wore the item alone: Wraithguard worn by player->equip left wraithguardEquipped at 0, and Sunder and Keening
         * still hurt the player. An item worn already is put on again and its script told again, as useItem does;
         * nothing is taken off. */
        aw_inventory_item_t it;const char *sound;
        if(who!=AW_MWVM_PLAYER){Q_snprintf(answer,capacity,"%s: the player only for now.\n",name);break;}
        if(!AW_InventoryRead(l->arg[0],&it) || AW_StateGet(&aw_state,AW_ITEM,it.id)<1){
            Q_snprintf(answer,capacity,"%s: %s not equipped (no such item, or not carried).\n",name,l->arg[0]);break;}
        if(equip_script(&it,0)){
            Q_snprintf(answer,capacity,"%s: %s taken by its script (PCSkipEquip): nothing worn.\n",name,it.id);break;}
        sound=AW_InventoryItemSound(&it,1);
        AW_CombatEquipmentStore();
        if(!AW_InventoryEquip(&aw_state,&it)){
            Q_snprintf(answer,capacity,"%s: %s not equipped (no such item, or not carried).\n",name,l->arg[0]);break;}
        equip_script(&it,1);
        AW_CombatEquipmentChanged();
        if(sound)ui_sound(sound);
        break;}
    case AW_MWCON_ADDSPELL:case AW_MWCON_REMOVESPELL:
        if((row=console_spell_row(l->arg[0]))<0){Q_snprintf(answer,capacity,"%s: no such spell id: %s\n",name,l->arg[0]);break;}
        n=(int)host_spell(k,who,command==AW_MWCON_ADDSPELL?1:2,row);
        Q_snprintf(answer,capacity,"%s %s -> %d\n",name,l->arg[0],n);
        break;
    case AW_MWCON_ENABLE:case AW_MWCON_DISABLE:case AW_MWCON_GETDISABLED:
        n=(int)host_object(k,who,command==AW_MWCON_ENABLE?AWM_ENABLE:command==AW_MWCON_DISABLE?AWM_DISABLE:AWM_GETDISABLED,0);
        if(command==AW_MWCON_GETDISABLED)Q_snprintf(answer,capacity,"%s -> %d\n",name,n);
        break;
    case AW_MWCON_GETPOS:
        i=tolower((unsigned char)l->arg[0][0])-'x';
        if(i<0 || i>2){Q_snprintf(answer,capacity,"%s: X, Y or Z.\n",name);break;}
        Q_snprintf(answer,capacity,"%s %c -> %g\n",name,'X'+i,(double)host_position(k,who,i));
        break;
    case AW_MWCON_SETPOS:case AW_MWCON_SETANGLE:case AW_MWCON_GETANGLE:
        console_texts[0]=l->arg[0];strings[0]=CONSOLE_STRING>>8;strings[1]=CONSOLE_STRING&255;
        numbers[0].f=l->args>1?console_number(l->arg[1]):0;
        host_call(k,who,command==AW_MWCON_SETPOS?AWF_SETPOS:command==AW_MWCON_SETANGLE?AWF_SETANGLE:AWF_GETANGLE,
                  numbers,command==AW_MWCON_GETANGLE?0:1,strings,1,&result);
        if(command==AW_MWCON_GETANGLE)Q_snprintf(answer,capacity,"%s %s -> %g\n",name,l->arg[0],(double)result.f);
        break;
    case AW_MWCON_POSITION:case AW_MWCON_AITRAVEL:
        for(i=0;i<3;i++)numbers[i].f=console_number(l->arg[i]);
        numbers[3].f=l->args>3?console_number(l->arg[3]):0;
        host_call(k,who,command==AW_MWCON_POSITION?AWF_POSITION:AWF_AITRAVEL,numbers,4,strings,0,&result);
        break;
    case AW_MWCON_POSITIONCELL:case AW_MWCON_PLACEITEMCELL:case AW_MWCON_AIFOLLOWCELL:case AW_MWCON_AIESCORTCELL:
    case AW_MWCON_GETPCCELL:
        /* v0.0.68: the cell by its name in the compiled file's cell table (CELN), then the compiled line's work
         * (console_cell_line above); until v0.0.68 PositionCell took the player to the cell by dbg tp, its point not
         * applied, and the others stayed planned */
        console_cell_line(k,who,command,l,answer,capacity);
        break;
    case AW_MWCON_AIWANDER:
        for(n=0;n<l->args && n<AW_MWCON_ARGS;n++)values[n]=(int32_t)console_number(l->arg[n]);
        host_wander(k,who,values,n);
        break;
    case AW_MWCON_AIFOLLOW:case AW_MWCON_AIESCORT:
        /* AIFollow ID DURATION [X Y Z]; AIEscort ID DURATION X Y Z */
        console_texts[0]=l->arg[0];strings[0]=CONSOLE_STRING>>8;strings[1]=CONSOLE_STRING&255;
        for(i=1;i<l->args && i<5;i++)numbers[i-1].f=console_number(l->arg[i]);
        host_call(k,who,command==AW_MWCON_AIFOLLOW?AWF_AIFOLLOW:AWF_AIESCORT,numbers,4,strings,1,&result);
        break;
    case AW_MWCON_CHANGEWEATHER:case AW_MWCON_MODREGION:
        /* v0.0.68: the region by its typed id (RGNS), then the compiled line's call (console_weather above) */
        console_weather(k,who,command,l,answer,capacity);
        break;
    case AW_MWCON_BECOMEWEREWOLF:case AW_MWCON_SETWEREWOLFACROBATICS:
        /* v0.0.68: the werewolf's game settings from the compiled file (WERE), then the compiled line's call */
        console_werewolf(k,who,command,target,answer,capacity);
        break;
    case AW_MWCON_STARTSCRIPT:case AW_MWCON_STOPSCRIPT:case AW_MWCON_SCRIPTRUNNING:
        /* v0.0.68: the global script by its id (SCRH), then the compiled line's work */
        console_script(command,l,answer,capacity);
        break;
    case AW_MWCON_PLAYSOUND:case AW_MWCON_PLAYSOUNDVP:case AW_MWCON_PLAYSOUND3D:case AW_MWCON_PLAYSOUND3DVP:
    case AW_MWCON_GETSOUNDPLAYING:case AW_MWCON_STREAMMUSIC:case AW_MWCON_SAYDONE:
        /* v0.0.68: the sound or music row by its name, then the compiled line's host call */
        console_sound(k,who,e,command,l,answer,capacity);
        break;
    case AW_MWCON_PLACEATPC:case AW_MWCON_PLACEATME:case AW_MWCON_PLACEITEM:
        /* v0.0.68: the object's PLAC row by its id, then the compiled line's host call */
        console_place(k,who,command,l,answer,capacity);
        break;
    case AW_MWCON_REMOVESPELLEFFECTS:case AW_MWCON_EXPLODESPELL:case AW_MWCON_GETSPELLEFFECTS:case AW_MWCON_GETEFFECT:
    case AW_MWCON_HASITEMEQUIPPED:case AW_MWCON_DROP:case AW_MWCON_ADDTOPIC:case AW_MWCON_CAST:
        /* v0.0.68: the spell, item, effect or topic row by its id, then the compiled line's host call */
        console_spells(k,who,command,l,answer,capacity);
        break;
    }
    console_texts[0]=NULL;
    AW_MwvmScratchEnd(k);
    return 1;
}
/* --- every other function the interpreter carries out, by the compiler's own table (id1/mwconsole-functions.txt,
 * tools/mwscript_console.py from tools/mwscript/functions.py): read a line at a time from the disk when a name is
 * not one of the console's own; nothing of it stays in memory. A line: NAME KIND ...; kind host: NUMBER RET ARGS
 * (the host's call by number, the arguments typed by the letters: c S a string, l s a whole number, f a fraction,
 * x z X j the game ignores them); actor: VERB STAT RET (host_actor); special: NUMBER RET ARGS (below) --- */
static int console_table_find(const char *name,char *out,int capacity){
    FILE *f=NULL;int n=(int)strlen(name),found=0;
    {extern int com_fopen_buffer;com_fopen_buffer=1024;COM_FOpenFile("mwconsole-functions.txt",&f);com_fopen_buffer=0;}
    if(!f)return 0;
    while(fgets(out,capacity,f))
        if(!Q_strncasecmp(out,(char *)name,n) && out[n]==' '){found=1;break;}
    fclose(f);
    return found;
}
static int console_special(const char *name,int k,int who,edict_t *e,const aw_mwcon_line_t *l,char *answer,int capacity){
    int32_t v;int row;
    if(!strcmp(name,"lock")){host_object(k,who,AWM_LOCK,l->args?(int32_t)console_number(l->arg[0]):-1);return 1;}
    if(!strcmp(name,"unlock")){host_object(k,who,AWM_UNLOCK,0);return 1;}
    if(!strcmp(name,"activate")){
        /* from the console the line is the player's use (as E): an object whose own script reads OnActivate passes it
         * to the script (the Ghostgate switches, the Marks carriers); else its default use (OpenMW OpActivate) */
        aw_mwvm_instance_t *in=who==AW_MWVM_SELF?AW_MwvmInstance(k):NULL;
        if(in && object_intercept(in->reference)){
            Q_snprintf(answer,capacity,"activate: used; its script's OnActivate takes it (reference %lu).\n",(unsigned long)in->reference);
            return 1;
        }
        host_object(k,who,AWM_ACTIVATE,0);return 1;
    }
    if(!strcmp(name,"getlocked")){Q_snprintf(answer,capacity,"getlocked -> %ld\n",(long)host_object(k,who,AWM_GETLOCKED,0));return 1;}
    if(!strcmp(name,"startcombat") || !strcmp(name,"stopcombat")){
        if(name[1]=='t' && name[2]=='a' && (!l->args || Q_strcasecmp((char *)l->arg[0],"player"))){
            Q_snprintf(answer,capacity,"startcombat: against the player only from the console for now.\n");return 1;}
        host_combat(k,who,name[2]=='a'?0:1,AW_MWVM_PLAYER);return 1;
    }
    if(!strcmp(name,"getdeadcount")){
        row=l->args?AW_ActorFind(l->arg[0]):AW_ACTOR_NONE;
        Q_snprintf(answer,capacity,"getdeadcount -> %ld\n",(long)(row==AW_ACTOR_NONE?0:host_dead_count(row)));return 1;
    }
    if(!strcmp(name,"getcurrentaipackage") || !strcmp(name,"getaipackagedone")){
        v=host_ai_package(k,who,name[3]=='c'?0:1);Q_snprintf(answer,capacity,"%s -> %ld\n",name,(long)v);return 1;}
    if(!strcmp(name,"getspell")){
        row=l->args?console_spell_row(l->arg[0]):-1;
        Q_snprintf(answer,capacity,"getspell -> %ld\n",(long)(row<0?0:host_spell(k,who,0,row)));return 1;
    }
    if(!strcmp(name,"getcommondisease") || !strcmp(name,"getblightdisease")){
        v=host_spell(k,who,name[3]=='c'?AWM_SPELL_COMMON_DISEASE:AWM_SPELL_BLIGHT_DISEASE,0);
        Q_snprintf(answer,capacity,"%s -> %ld\n",name,(long)v);return 1;
    }
    if(!strcmp(name,"getdistance")){   /* the game units between the target and the reference named (as GetDistance) */
        edict_t *o=l->args?console_resolve(l->arg[0]):NULL;vec3_t d;
        if(!o || !e){Q_snprintf(answer,capacity,"getdistance: no such reference here.\n");return 1;}
        VectorSubtract(o->v.origin,e->v.origin,d);
        Q_snprintf(answer,capacity,"getdistance -> %g\n",(double)(sqrt(DotProduct(d,d))*4));return 1;
    }
    /* MW-CONSOLE-COMMANDS-62 family 7 (v0.0.68): the interpreter's own opcodes typed on the console, read as a script
     * line reads them (aw_mwvm.c AWM_MENUMODE, AWM_SECONDS, AWM_RANDOM, AWM_SQRT, AWM_GETBUTTONPRESSED, AWM_CELLCHANGED,
     * AWM_ONACTIVATE; codegen.py: DontSaveObject and Fall no code, XBox the constant 0). Rules from OpenMW 0.51
     * apps/openmw/mwscript/miscextensions.cpp (OpMenuMode, OpRandom, OpGetSecondsPassed, OpXBox, OpOnActivate,
     * OpDontSaveObject, OpGetSquareRoot, OpFall), cellextensions.cpp OpCellChanged, guiextensions.cpp OpGetButtonPressed:
     * the console is a menu, so MenuMode reads 1 while it is open; GetButtonPressed takes the message box's answer, as
     * OpenMW's readPressedButton does; CellChanged and OnActivate read the target's own attached script (never the
     * scratch instance: CONSOLE-SHOWVARS-SCRATCH-INSTANCE-66), and OnActivate hands that object's next use to its
     * script, as OpenMW's does on any reference (its Activate gives it back) */
    if(!strcmp(name,"menumode")){Q_snprintf(answer,capacity,"menumode -> %d\n",host_menu_mode());return 1;}
    if(!strcmp(name,"getsecondspassed")){
        Q_snprintf(answer,capacity,"getsecondspassed -> %g\n",(double)AW_MwvmFrameSeconds());return 1;}
    if(!strcmp(name,"random") || !strcmp(name,"getsquareroot")){
        float x;
        if(!l->args){Q_snprintf(answer,capacity,"%s: one number.\n",name);return 1;}
        x=console_number(l->arg[0]);
        if(name[0]=='r')Q_snprintf(answer,capacity,"random -> %g\n",(double)AW_MwvmRandom((int32_t)x));
        else Q_snprintf(answer,capacity,"getsquareroot -> %g\n",x>0?sqrt(x):0.0);   /* a negative number: 0, as AWM_SQRT */
        return 1;
    }
    if(!strcmp(name,"xbox")){Q_snprintf(answer,capacity,"xbox -> 0\n");return 1;}
    if(!strcmp(name,"getbuttonpressed")){Q_snprintf(answer,capacity,"getbuttonpressed -> %d\n",host_button(k));return 1;}
    if(!strcmp(name,"dontsaveobject") || !strcmp(name,"fall")){
        Q_snprintf(answer,capacity,"%s: nothing to do, as in OpenMW.\n",name);return 1;}
    if(!strcmp(name,"cellchanged") || !strcmp(name,"onactivate")){
        aw_mwvm_instance_t *in=who==AW_MWVM_SELF?AW_MwvmInstance(k):NULL;
        v=!in || !in->reference?-1:name[0]=='c'?AW_MwvmCellChanged(in->reference):AW_MwvmOnActivate(in->reference);
        if(v<0)Q_snprintf(answer,capacity,"%s -> 0 (the target has no script of its own here)\n",name);
        else Q_snprintf(answer,capacity,"%s -> %ld\n",name,(long)v);
        return 1;
    }
    return 0;
}
static int console_table(const char *target,const aw_mwcon_line_t *l,char *answer,int capacity){
    static char row[160];char name[64],kind[16],ret[4],args[64];int a,b,k,who,i,j,nn=0,ns=0,got;edict_t *e;
    aw_mwcell_t numbers[16],result;unsigned char strings[8];const char *p;
    if(!console_table_find(l->name,row,sizeof(row)))return -1;
    args[0]=0;b=0;
    if(Q_sscanf(row,"%63s %15s",name,kind)<2)return -1;
    if(!strcmp(kind,"actor")){if(Q_sscanf(row,"%63s %15s %d %d %3s",name,kind,&a,&b,ret)<5)return -1;}
    else if(Q_sscanf(row,"%63s %15s %d %3s %63s",name,kind,&a,ret,args)<4)return -1;
    if(!console_begin(target,&k,&who,&e))return 0;
    memset(numbers,0,sizeof(numbers));memset(strings,0,sizeof(strings));result.i=0;
    if(!strcmp(kind,"actor")){   /* A the verb, B the stat */
        aw_mwcell_t v;int whole=b>=AWA_LEVEL && a!=AWV_RATIO;
        v.i=0;
        if(a!=AWV_GET && a!=AWV_RATIO){
            if(!l->args){Q_snprintf(answer,capacity,"%s: one number.\n",l->name);AW_MwvmScratchEnd(k);return 1;}
            if(whole)v.i=(int32_t)console_number(l->arg[0]);else v.f=console_number(l->arg[0]);
        }
        result=host_actor(k,who,a,b,v);
        /* SAVE-ANCESTRY-75: the debug-use mark */
        if(a!=AWV_GET && a!=AWV_RATIO && who==AW_MWVM_PLAYER)AW_DebugUse(AW_DEBUG_USE_STATS);
        else if(a!=AWV_GET && a!=AWV_RATIO)AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
        if(a==AWV_GET || a==AWV_RATIO)Q_snprintf(answer,capacity,"%s -> %g\n",l->name,whole?(double)result.i:(double)result.f);
        AW_MwvmScratchEnd(k);return 1;
    }
    if(!strcmp(kind,"special")){
        got=console_special(name,k,who,e,l,answer,capacity);
        if(got && (!strcmp(name,"lock") || !strcmp(name,"unlock") || !strcmp(name,"activate") ||
                   /* SAVE-ANCESTRY-75: the debug-use mark */
                   !strcmp(name,"startcombat") || !strcmp(name,"stopcombat")))AW_DebugUse(AW_DEBUG_USE_WORLD);
        AW_MwvmScratchEnd(k);return got?1:-1;
    }
    for(i=0,j=0,p=args;*p && *p!='\n' && j<l->args;p++){
        if(*p=='/' || *p=='-')continue;
        if(*p=='j'){continue;}
        if((*p=='c' || *p=='S' || *p=='x' || (*p=='z' && !isdigit((unsigned char)l->arg[j][0]))) && ns<4){
            console_texts[ns]=l->arg[j];strings[2*ns]=CONSOLE_STRING>>8;strings[2*ns+1]=(unsigned char)(CONSOLE_STRING&255)+ns;
            ns++;j++;
        }else if(nn<16){
            if(*p=='f')numbers[nn].f=console_number(l->arg[j]);else numbers[nn].i=(int32_t)console_number(l->arg[j]);
            nn++;j++;
        }
        i++;
    }
    got=host_call(k,who,a,numbers,nn,strings,ns,&result);
    /* SAVE-ANCESTRY-75: the debug-use mark */
    if(got && ret[0]=='-' && strstr(name,"soulgem"))AW_DebugUse(AW_DEBUG_USE_ITEMS);
    /* SAVE-ANCESTRY-75: the debug-use mark */
    if(got && ret[0]=='-' && !strstr(name,"soulgem"))AW_DebugUse(AW_DEBUG_USE_WORLD);
    for(i=0;i<4;i++)console_texts[i]=NULL;
    AW_MwvmScratchEnd(k);
    if(!got)Q_snprintf(answer,capacity,"%s: not carried out here with these arguments.\n",l->name);
    else if(ret[0]=='l')Q_snprintf(answer,capacity,"%s -> %ld\n",l->name,(long)result.i);
    else if(ret[0]=='f')Q_snprintf(answer,capacity,"%s -> %g\n",l->name,(double)result.f);
    return 1;
}
static void console_print(const char *text){Con_Printf("%s",text);}
int AW_MwConsoleLine(const char *text){
    static const aw_mwcon_host_t h={console_exec,console_command,console_stat,console_print,console_table};
    return AW_MwConsoleRun(text,&h);
}
/* --- the console target finder (dbg mw target; the original selects by a click): the references of this map with an
 * id, nearest first, typed to filter by name, id, kind; Enter sets the target of lines without "id->". The rows are
 * held only while the box is open --- */
#define FINDER_ROWS 256
typedef struct {short entity;char label[80];} finder_row_t;
static finder_row_t *finder;static int finder_count;
static const char *finder_label(void *ctx,int row){(void)ctx;return row>=0 && row<finder_count?finder[row].label:"";}
static void finder_set(edict_t *e){
    const char *id=edict_id(e);
    if(!e || !id){console_entity=0;console_id[0]=0;Con_Printf("Console target: the player.\n");return;}
    console_entity=NUM_FOR_EDICT(e);Q_snprintf(console_id,sizeof(console_id),"%s",id);
    Con_Printf("Console target: %s (lines without id-> run on it; dbg mw target clear: the player).\n",console_id);
}
static void finder_chosen(void *ctx,int row){(void)ctx;if(row>=0 && row<finder_count)finder_set(EDICT_NUM(finder[row].entity));}
static void finder_closed(void *ctx){(void)ctx;if(finder)free(finder);finder=NULL;finder_count=0;}
static int finder_near(const void *a,const void *b){
    return atoi(((const finder_row_t *)a)->label+67)-atoi(((const finder_row_t *)b)->label+67);
}
static void mw_target(void){
    aw_listbox_spec_t s;int i;
    if(Cmd_Argc()>=2 && !Q_strcasecmp(Cmd_Argv(1),"clear")){finder_set(NULL);return;}
    if(!sv.active || !sv_player){Con_Printf("Not in a game.\n");return;}
    if(Cmd_Argc()>=2){
        edict_t *e=console_resolve(Cmd_Argv(1));
        if(!e || e==sv_player)Con_Printf("No reference %s on this map.\n",Cmd_Argv(1));else finder_set(e);
        return;
    }
    if(finder || !(finder=(finder_row_t *)AW_TryMalloc(FINDER_ROWS*sizeof(*finder)))){Con_Printf("Target list: no memory.\n");return;}
    for(i=1;i<sv.num_edicts && finder_count<FINDER_ROWS;i++){
        edict_t *x=EDICT_NUM(i);const char *id=edict_id(x),*name;vec3_t d;finder_row_t *r;
        if(x->free || !id || x==sv_player)continue;
        name=x->v.netname && pr_strings[x->v.netname]?pr_strings+x->v.netname:id;
        VectorSubtract(x->v.origin,sv_player->v.origin,d);
        r=&finder[finder_count++];r->entity=(short)i;
        /* name, id, kind (its class), distance in the original's units; the distance at column 67 for the sort */
        Q_snprintf(r->label,sizeof(r->label),"%-22.22s %-24.24s %-18.18s %5d",name,id,pr_strings+x->v.classname,
                   (int)(sqrt(DotProduct(d,d))*4));
    }
    if(!finder_count){finder_closed(NULL);Con_Printf("No reference with an id on this map.\n");return;}
    qsort(finder,(size_t)finder_count,sizeof(*finder),finder_near);
    memset(&s,0,sizeof(s));
    s.title="Console target: type to filter (name, id, kind), Enter sets it";
    s.count=finder_count;s.label=finder_label;s.chosen=finder_chosen;s.closed=finder_closed;
    if(!AW_ListBoxOpen(&s))finder_closed(NULL);
}
/* the console prompt's label of the target ("" the player) */
const char *AW_MwConsoleTarget(void){return console_entity?console_id:"";}
int AW_MwscriptRunResult(const char *record,unsigned long reference,const char *text,int length){
    int speaker=-1,k,chosen,row_speaker,broken,ran;
    if(!text || length<=0)return 0;
    for(k=0;k<AW_MwvmInstanceCount();k++){   /* the speaker's attached script, when it has one */
        aw_mwvm_instance_t *in=AW_MwvmInstance(k);
        if(in && (in->flags&(AWI_USED|AWI_GLOBAL))==AWI_USED && in->reference==(uint32_t)reference){speaker=in->script;break;}
    }
    AW_MwscriptResultsPrepare();
    if(!results_file)return 0;
    chosen=AW_MwvmFindDialogue(read_file_at,NULL,AW_MwvmTextHash(text,length),length,speaker,&row_speaker,&broken);
    (void)record;
    if(chosen<0){results_missing++;Con_DPrintf("Dialogue: no compiled result script for this answer\n");return 0;}
    if(broken){
        char name[64];read_string(AW_MwvmScriptName(chosen),name,sizeof(name));results_broken++;
        Con_DPrintf("Dialogue: result script %s did not compile; its answer runs without it\n",name);return -1;
    }
    results_run++;
    /* the locals are those the row was compiled with (its speaker script): never another script's layout */
    script_depth++;ran=AW_MwvmRunDialogue(chosen,(uint32_t)reference,row_speaker);script_depth--;   /* SAVE-INSIDE-SCRIPT-STEP-66 */
    return ran;
}
