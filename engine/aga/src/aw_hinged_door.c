/* SPDX-License-Identifier: GPL-2.0-or-later
 * Ordinary hinged doors: placed DOOR records without a destination. The use
 * key turns one about its placement's origin and Z axis (the model's hinge)
 * by 90 degrees over one second, and back on the next use; its drawing and
 * collision turn with it. Rules from OpenMW (read, not copied):
 *   apps/openmw/mwclass/door.cpp Door::activate: a locked door plays
 *     "LockedDoor" and stays shut; an idle door at its placed rotation opens,
 *     otherwise closes; a moving door reverses; opening plays the DOOR
 *     record's Open Sound (SNAM), closing its Close Sound (ANAM).
 *   apps/openmw/mwworld/worldimp.cpp World::rotateDoor: Z rotation from the
 *     placed value to +90 degrees at 90 degrees a second; a step that would
 *     turn the door into an actor is undone (the door holds, its sound stops)
 *     and tried again on the next frame.
 *   components/esm3/cellref.cpp: a content file's reference is locked when it
 *     has a lock level above 0 or names a key (the builder's LOCKED flag).
 * Quake mechanisms reused: a legacy room map's door is its func_wall edict
 * (angles drawn by R_RotateBmodel, collided by SV_ClipMoveToEntity, relinked
 * by SV_LinkEdict with the rotation box); a CHIM placement keeps its yaw in
 * its render entity and its collision sine/cosine (chim/chim_chunks.c
 * ChimChunks_DoorYaw on a frame, chim/chim_room.c ChimRoom_DoorYaw in a CHIM
 * room). The census hall door is one of them; the opening story holds its
 * lock (aw_hinged_story, aw_opening.c). Cost: a closed or open door does nothing per frame;
 * the prompt looks only when a door is within reach (one point trace), and
 * only moving doors (at most one second each) are turned and tested. */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_hinged_door.h"
#include "aw_activate.h"   /* AW_EFFECT_TELEKINESIS (TELEKINESIS-EFFECT-73) */
#include "aw_activated.h"
#include "aw_state.h"
#include "aw_inventory.h"
#include "aw_security.h"
#include "aw_vanish.h"
#include "chim/chim.h"
#include "aw_trackplay.h"
#include "aw_move.h"

#define HD_ROWS 2048		/* placed doors in the table (the original game has 1,026) */
#define HD_BASES 256		/* DOOR base records named by the rows */
#define HD_SOUNDS 64		/* converted samples */
#define HD_PLACED 256		/* doors of the current map (edicts and CHIM placements) */
#define HD_REACH 56.f		/* the load doors' reach (aw_scene.c door_hit) */
#define HD_CHANNEL 6
#define HD_NAME 32
typedef struct {unsigned ref;unsigned short base;unsigned char lock,flags;} hd_row_t;
typedef struct {short open,close;char name[HD_NAME];} hd_base_t;
typedef struct {char path[28];float volume,seconds;} hd_sound_t;
typedef struct {
    unsigned pid,ref;		/* pid: the CHIM placement (edict 0) */
    int edict,row;			/* edict: the func_wall's number, 0 for a placement */
    vec3_t origin;
    float radius,closed,amount;	/* closed: placed yaw; amount: degrees open, 0..90 */
    signed char dir,sounding;	/* dir: +1 opening, -1 closing, 0 still */
    signed char held;			/* 1 while it holds against the player (the words are shown once) */
} hd_door_t;
static hd_row_t rows[HD_ROWS];static hd_base_t bases[HD_BASES];static hd_sound_t sounds[HD_SOUNDS];
static int row_count,base_count,sound_count,locked_sound=-1,loaded;
static hd_door_t placed[HD_PLACED];static int placed_count,moving,overflow;
/* DEBUG-GOD-LOCKED-DOORS-51: the K rows (every locked load door, every hinged door naming a key) and their key IDs. */
#define HD_LOCKS 512
#define HD_KEY_POOL 6144
typedef struct {unsigned ref;unsigned char lock,flags;unsigned short key;} hd_lock_t;   /* key: pool offset + 1, 0 none */
static hd_lock_t locks[HD_LOCKS];static int lock_count,key_pool_used;static char key_pool[HD_KEY_POOL];
static char key_used[48];   /* GMST sKeyUsed */
/* WORLD-BUTTONS-62: the M rows, references ascending; pid: its CHIM placement once loaded (loaded 1; a CHIM room
 * numbers its placements from 0, so pid 0 is one); shift: how far the scripts moved it (map units); turn: how far they
 * turned it (Quake angles: pitch, yaw, roll); since: travel since its efrags were last relinked, -1 while a loaded
 * placement waits for the next tick.
 * MWSCRIPT-ROTATE-NO-ENTITY-59 (v0.0.70): beside them, in the same ascending order, up to HD_ADOPTED rows the game
 * makes at run time (adopted): a placement of the loaded CHIM room a script names (Rotate, Move, MoveWorld, SetPos,
 * SetAngle, SetAtStart) that is no M row, at its script's first call (AW_MoverAdopt; the builder lists only the movers
 * a use, the water or another script drives: the plague rocks of Mournhold move on a quest stage, the signs and
 * floating crates of the rooms on their own). OpenMW 0.53 moves and turns any reference of the loaded cell this way
 * (mwscript/transformationextensions.cpp OpRotate, OpMove, OpMoveWorld, OpSetPos). Since the outdoor half (v0.0.70) a
 * placement of the streamed frame is adopted too, the script's own object found where it stands (the swinging signs
 * and lanterns of SignRotate, the crates of Float outdoors; chim/chim_room.c ChimFrame_Adopt). An adopted row that is
 * back at its start at a map change goes; one its script put back at its start before (oscillates: a sign that swings,
 * a crate that bobs) goes then too, wherever it is, since its pose is its script's passing state; the others are kept
 * with the game (AWMV). Full, a row of the first kinds makes room (mover_evict). (128 + 64) x 40 = 7,680 bytes. */
#define HD_MOVERS 128
#define HD_ADOPTED 64
typedef struct {unsigned ref,pid;vec3_t shift,turn;float since;unsigned char loaded,adopted,oscillates;} hd_mover_t;
#define MOVED(m) ((m)->shift[0] || (m)->shift[1] || (m)->shift[2] || (m)->turn[0] || (m)->turn[1] || (m)->turn[2])
static hd_mover_t movers[HD_MOVERS+HD_ADOPTED];static int mover_count,mover_pending,adopted_count;
static unsigned long adopted_made,adopted_refused,adopted_dropped;
static void movers_pending(void);
/* MWSCRIPT-ROTATE-NO-ENTITY-59: the loaded CHIM room's placement of REFERENCE (the one nearest NEAR, map units; NULL
 * the first), else the loaded frame's (the one standing at NEAR; none without it), taken by the movers' hooks from now
 * on (its pid in *PID); 0 when nothing loaded draws it (chim/chim_room.c ChimPlace_Adopt, which sets it; NULL in a
 * build without the CHIM rooms) */
extern int (*aw_chim_place_adopt)(unsigned reference,const float *near,unsigned *pid);
/* TRAPS-WHEN-OPENED-63: the T rows, references ascending (every placed door and container that names a trap spell),
 * each with its spell's place in the pool of distinct spell ids. 768 x 6 + 128 x 2 + 3,072 = 7,936 bytes; the
 * original's Morrowind.esm has 457 rows and 85 spells (tools/world_mechanisms.py). */
#define HD_TRAPS 768
#define HD_TRAP_SPELLS 128
#define HD_TRAP_POOL 3072
typedef struct {unsigned ref;unsigned short spell;} hd_trap_t;   /* spell: index into trap_spell */
static hd_trap_t traps[HD_TRAPS];static int trap_count,trap_spell_count,trap_pool_used;
static unsigned short trap_spell[HD_TRAP_SPELLS];static char trap_pool[HD_TRAP_POOL];
static unsigned long traps_sprung,traps_disarmed,traps_missed;
/* LOCKPICK-OPEN-67: the O rows, references ascending (every door with an owner or an owning faction, locked, trapped
 * or neither: whom a pick, a probe or Open on it trespasses against; a script or the Lock effect locks a door the data
 * leave open, DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75), each owner id once in the pool. OWNED-FACTION-RANK-GLOBAL-
 * IGNORED-67: an R row gives an owner the faction rank it asks of a member (its rank byte) and the global variable whose
 * non-zero value frees it (the globals table, references ascending; its name in the same pool). 256 x 8 + 2,560 + 32 x
 * 8 = 4,864 bytes; the masters' own count: 226 rows, 1,825 bytes of owner ids, 7 ranks above 0, 14 globals, 2,076
 * bytes with their names (tools/prepare_door_audio.py door_owners). */
#define HD_OWNERS 256
#define HD_OWNER_POOL 2560
#define HD_GLOBALS 32
typedef struct {unsigned ref;unsigned short owner;unsigned char faction,rank;} hd_owner_t;   /* owner: pool offset */
typedef struct {unsigned ref;unsigned short name;} hd_global_t;                               /* name: pool offset */
static hd_owner_t owners[HD_OWNERS];static int owner_count,owner_pool_used;static char owner_pool[HD_OWNER_POOL];
static hd_global_t owner_globals[HD_GLOBALS];static int owner_global_count;
/* dbg doorlocks on|off (the coordinator, 2026-10-27: on by default, a debug switch until lockpicks and the Open
 * spell exist; no cvar: the resident registry is full). Not saved. */
static int door_locks=1;
int (*aw_hinged_story)(unsigned ref,int event);
static int story(unsigned ref,int event){return aw_hinged_story?aw_hinged_story(ref,event):-1;}

/* the first N bytes of A and B the same with A-Z folded (the game's ids are case-blind) */
static int same_folded(const char *a,const char *b,int n){
    int i,x,y;
    for(i=0;i<n;i++){
        x=(unsigned char)a[i];y=(unsigned char)b[i];
        if(x>='A' && x<='Z')x+=32;
        if(y>='A' && y<='Z')y+=32;
        if(x!=y)return 0;
    }
    return 1;
}
static int valid_path(const char *s){
    int i;
    if(strncmp(s,"doors/d",7) || strlen(s)!=27 || strcmp(s+23,".wav"))return 0;
    for(i=7;i<23;i++)if(!((s[i]>='0' && s[i]<='9') || (s[i]>='a' && s[i]<='f')))return 0;
    return 1;
}
/* the pool offset of the owner or global id ID (LEN characters, folded alike), added when new; -1 when no room */
static int owner_pool_id(const char *id,int len){
    int k;
    for(k=0;k<owner_pool_used;k+=(int)strlen(owner_pool+k)+1)
        if((int)strlen(owner_pool+k)==len && same_folded(owner_pool+k,id,len))return k;
    if(owner_pool_used+len+1>HD_OWNER_POOL)return -1;
    k=owner_pool_used;memcpy(owner_pool+k,id,len);owner_pool[k+len]=0;owner_pool_used+=len+1;
    return k;
}
/* the O row of REFERENCE among those read (binary search; rows ascending), NULL for none */
static hd_owner_t *owner_row(unsigned reference){
    int low=0,high=owner_count-1,mid;
    while(low<=high){
        mid=(low+high)/2;
        if(owners[mid].ref==reference)return &owners[mid];
        if(owners[mid].ref<reference)low=mid+1;else high=mid-1;
    }
    return NULL;
}
/* id1/hinged-doors.txt (tools/prepare_door_audio.py), read once:
 *   AWHD1
 *   W <doors/d<16 hex>.wav> <volume 0..1> <seconds>     samples, numbered in order
 *   B <open W or -1> <close W or -1> <name>             DOOR records, numbered in order
 *   D <reference> <B> <lock level 0..255> <flags>       placed doors, references ascending
 *   L <W>                                               the locked sound
 *   K, U, M, T                                          locks and keys, the key's line, movers, traps (below)
 *   O <reference> <0 an NPC, 1 a faction> <owner id>     a door's owner, references ascending
 *   R <reference> <rank 0..255> <global or ->           its O row's rank asked of a member and freeing global
 * A D row that breaks a rule is left out. A bad W or B row would renumber
 * every row after it, so it drops the whole table (no doors, never wrong
 * sounds or names). */
static void load(void){
    FILE *f=NULL;char line[192],path[64],extra;int a,b,c,n,bad=0;unsigned ref;float level,seconds;
    if(loaded)return;
    loaded=1;
    if(COM_FOpenFile("hinged-doors.txt",&f)<0 || !f)return;
    if(!fgets(line,sizeof(line),f) || strcmp(line,"AWHD1\n")){fclose(f);return;}
    while(fgets(line,sizeof(line),f)){
        if(line[0]=='W' && line[1]==' '){
            if(sound_count>=HD_SOUNDS || Q_sscanf(line+2,"%63s %f %f %c",path,&level,&seconds,&extra)!=3 ||
               !valid_path(path) || !(level>=0 && level<=1) || !(seconds>=0 && seconds<=30)){bad=1;break;}
            strcpy(sounds[sound_count].path,path);sounds[sound_count].volume=level;sounds[sound_count++].seconds=seconds;
        }else if(line[0]=='B' && line[1]==' '){
            hd_base_t *e;
            if(base_count>=HD_BASES || Q_sscanf(line+2,"%d %d %n",&a,&b,&n)!=2 || a<-1 || b<-1 ||
               a>=sound_count || b>=sound_count){bad=1;break;}
            e=&bases[base_count++];e->open=(short)a;e->close=(short)b;
            for(c=0;c<HD_NAME-1 && line[2+n+c] && line[2+n+c]!='\n' && line[2+n+c]!='\r';c++)
                e->name[c]=(unsigned char)line[2+n+c]<32?'?':line[2+n+c];
            e->name[c]=0;
        }else if(line[0]=='D' && line[1]==' '){
            if(row_count>=HD_ROWS || Q_sscanf(line+2,"%u %d %d %d %c",&ref,&a,&b,&c,&extra)!=4 || a<0 || a>=base_count ||
               b<0 || b>255 || c<0 || c>15 || (row_count && ref<=rows[row_count-1].ref))continue;
            rows[row_count].ref=ref;rows[row_count].base=(unsigned short)a;
            rows[row_count].lock=(unsigned char)b;rows[row_count++].flags=(unsigned char)c;
        }else if(line[0]=='L' && line[1]==' '){
            if(Q_sscanf(line+2,"%d %c",&a,&extra)==1 && a>=0 && a<sound_count)locked_sound=a;
        }else if(line[0]=='K' && line[1]==' '){
            /* a lock row: left out when it breaks a rule (out of order, no room); never renumbers anything */
            char *key;int len;
            n=0;
            if(lock_count>=HD_LOCKS || Q_sscanf(line+2,"%u %d %d%n",&ref,&b,&c,&n)!=3 || b<0 || b>255 || c<0 || c>15 ||
               (lock_count && ref<=locks[lock_count-1].ref))continue;
            key=line+2+n;while(*key==' ')key++;
            len=(int)strcspn(key,"\r\n");
            locks[lock_count].key=0;
            if(len>0){
                if(len>63 || key_pool_used+len+1>HD_KEY_POOL)continue;
                memcpy(key_pool+key_pool_used,key,len);key_pool[key_pool_used+len]=0;
                locks[lock_count].key=(unsigned short)(key_pool_used+1);key_pool_used+=len+1;
            }
            locks[lock_count].ref=ref;locks[lock_count].lock=(unsigned char)b;locks[lock_count++].flags=(unsigned char)c;
        }else if(line[0]=='U' && line[1]==' '){
            n=(int)strcspn(line+2,"\r\n");if(n>(int)sizeof(key_used)-1)n=sizeof(key_used)-1;
            memcpy(key_used,line+2,n);key_used[n]=0;
        }else if(line[0]=='M' && line[1]==' '){
            /* a scripted mover (WORLD-BUTTONS-62): left out when out of order or there is no room */
            if(mover_count>=HD_MOVERS || Q_sscanf(line+2,"%u %c",&ref,&extra)!=1 ||
               (mover_count && ref<=movers[mover_count-1].ref))continue;
            memset(&movers[mover_count],0,sizeof(movers[0]));movers[mover_count++].ref=ref;
        }else if(line[0]=='T' && line[1]==' '){
            /* a trapped reference (TRAPS-WHEN-OPENED-63): left out when out of order, its spell id unusable or no room */
            char *id;int len,k;
            n=0;
            if(trap_count>=HD_TRAPS || Q_sscanf(line+2,"%u%n",&ref,&n)!=1 ||
               (trap_count && ref<=traps[trap_count-1].ref))continue;
            id=line+2+n;while(*id==' ')id++;
            len=(int)strcspn(id,"\r\n");
            if(len<=0 || len>63)continue;
            for(k=0;k<trap_spell_count;k++){
                const char *s=trap_pool+trap_spell[k];
                if((int)strlen(s)==len && same_folded(s,id,len))break;
            }
            if(k==trap_spell_count){
                if(k>=HD_TRAP_SPELLS || trap_pool_used+len+1>HD_TRAP_POOL)continue;
                memcpy(trap_pool+trap_pool_used,id,len);trap_pool[trap_pool_used+len]=0;
                trap_spell[trap_spell_count++]=(unsigned short)trap_pool_used;trap_pool_used+=len+1;
            }
            traps[trap_count].ref=ref;traps[trap_count++].spell=(unsigned short)k;
        }else if(line[0]=='O' && line[1]==' '){
            /* a door's owner (LOCKPICK-OPEN-67): left out when out of order, its id unusable or no room */
            char *id;int len,k,faction;
            n=0;
            if(owner_count>=HD_OWNERS || Q_sscanf(line+2,"%u %d%n",&ref,&faction,&n)!=2 || faction<0 || faction>1 ||
               (owner_count && ref<=owners[owner_count-1].ref))continue;
            id=line+2+n;while(*id==' ')id++;
            len=(int)strcspn(id,"\r\n");
            if(len<=0 || len>32 || (k=owner_pool_id(id,len))<0)continue;
            owners[owner_count].ref=ref;owners[owner_count].owner=(unsigned short)k;owners[owner_count].rank=0;
            owners[owner_count++].faction=(unsigned char)faction;
        }else if(line[0]=='R' && line[1]==' '){
            /* OWNED-FACTION-RANK-GLOBAL-IGNORED-67: an owner's rank and freeing global; left out when it names no O row,
             * its rank or global is unusable, out of order or no room (the owner then asks no rank, has no global) */
            char name[40];int rank,len,k,i;hd_owner_t *o;
            if(Q_sscanf(line+2,"%u %d %39s %c",&ref,&rank,name,&extra)!=3 || rank<0 || rank>255 ||
               !(o=owner_row(ref)))continue;
            len=(int)strlen(name);
            if(strcmp(name,"-")){
                for(i=0;i<len;i++)if((unsigned char)name[i]<33 || (unsigned char)name[i]>126)break;
                if(i<len || len>31 || owner_global_count>=HD_GLOBALS ||
                   (owner_global_count && ref<=owner_globals[owner_global_count-1].ref) ||
                   (k=owner_pool_id(name,len))<0)continue;
                owner_globals[owner_global_count].ref=ref;owner_globals[owner_global_count++].name=(unsigned short)k;
            }
            o->rank=(unsigned char)rank;
        }else{bad=1;break;}
    }
    if(bad){row_count=base_count=sound_count=lock_count=key_pool_used=mover_count=0;locked_sound=-1;key_used[0]=0;
            trap_count=trap_spell_count=trap_pool_used=0;owner_count=owner_pool_used=owner_global_count=0;}
    fclose(f);
}
int AW_HingedDoorRow(unsigned reference){
    int low=0,high,mid;
    load();high=row_count-1;
    while(low<=high){
        mid=(low+high)/2;
        if(rows[mid].ref==reference)return mid;
        if(rows[mid].ref<reference)low=mid+1;else high=mid-1;
    }
    return -1;
}
/* Every placed DOOR without a destination, the census hall door included: its
 * lock is the story's (aw_hinged_story, aw_opening.c), its turn is everyone's. */
static int door_row(unsigned reference){return AW_HingedDoorRow(reference);}
/* The door's own lock in the game data: its level (1 when it is locked by a key only), 0 unlocked. */
static int original_lock(int row){
    if(!(rows[row].flags&AW_HINGE_LOCKED))return 0;
    return rows[row].lock?rows[row].lock:1;
}
/* A script's Lock and Unlock (aw_mwhost.c, set there; NULL in builds and tests without it): the level the scripts
 * left on REFERENCE, ORIGINAL when they set none. */
int (*aw_object_lock_level)(unsigned reference,int original);
/* CELL-CHANGES-59 slice 2 (aw_hinged_door.h; aw_mwhost.c sets them): a lock change kept on the world change list, and
 * a door's pose there. */
int (*aw_object_lock)(unsigned reference,int lock,int level);
int (*aw_door_open)(unsigned reference,int set);
/* The pose the door comes back in: open when the world change list holds it open, or (the census hall door, and an
 * older save) when the story says so. */
static int saved_open(unsigned reference){
    return (aw_door_open && aw_door_open(reference,-1)==1) || story(reference,AW_HINGE_STORY_SPAWN)==1;
}
/* Locked now: the story's word where it has one (the opening), else a script's lock, else the table's flag. */
static int locked(const hd_door_t *d){
    int s=story(d->ref,AW_HINGE_STORY_LOCK),original=original_lock(d->row);
    if(s>=0)return s!=0;
    return door_locks && (aw_object_lock_level?aw_object_lock_level(d->ref,original):original)>0;
}
/* The K row of REFERENCE, NULL for none (binary search; rows ascending). */
static const hd_lock_t *lock_row(unsigned reference){
    int low=0,high,mid;
    load();high=lock_count-1;
    while(low<=high){
        mid=(low+high)/2;
        if(locks[mid].ref==reference)return &locks[mid];
        if(locks[mid].ref<reference)low=mid+1;else high=mid-1;
    }
    return NULL;
}
/* The game data's lock level of a placed door (GetLocked on a door no script has locked), -1 not a door here:
 * a hinged door's D row, else a load door's K row (0 when it is not locked: a load door without a K row). */
int AW_HingedDoorOriginalLock(unsigned reference){
    int row=AW_HingedDoorRow(reference);const hd_lock_t *k;
    if(row>=0)return original_lock(row);
    k=lock_row(reference);
    return k && (k->flags&AW_HINGE_LOCKED)?(k->lock?k->lock:1):-1;
}
/* LOCKPICK-OPEN-67 (aw_security.h): a door's lock level now (a script's or a pick's change on the world change list,
 * else the data's) and the data's in *ORIGINAL; 0 for a door that is not locked or not one */
int AW_DoorLockLevel(unsigned reference,int *original){
    int level=AW_HingedDoorOriginalLock(reference);
    if(level<0)level=0;
    if(original)*original=level;
    return aw_object_lock_level?aw_object_lock_level(reference,level):level;
}
/* KEY-ONLY-LOCK-PICKABLE-75 (aw_security.h): the door's K row (every load door's lock and every hinged door with a
 * key) holds level 0, locked and a key: the data's lock held by its key alone; and no script or spell has changed the
 * lock since (aw_object_lock_level answers its ORIGINAL, -1 here, when the world change list holds no lock of it) */
int AW_DoorKeyOnly(unsigned reference){
    const hd_lock_t *k=lock_row(reference);
    if(!k || !(k->flags&AW_HINGE_LOCKED) || k->lock || !k->key)return 0;
    return !aw_object_lock_level || aw_object_lock_level(reference,-1)<0;
}
/* the owner a door's lock is held for against the player now (the O rows): 1 with its id (an NPC's, or a faction's when
 * *FACTION); 0 for a door no one owns, and (OWNED-FACTION-RANK-GLOBAL-IGNORED-67, through aw_owner_holds: aw_crime.c,
 * OpenMW 0.53 isOwned) for one its owner does not hold against the player: a member at or above the faction rank its R
 * row asks, or its global variable non-zero (a rented room's door). aw_owner_holds NULL (the tools' tests): it holds. */
int AW_DoorOwner(unsigned reference,char *owner,int size,int *faction){
    const hd_owner_t *o;const char *global="";int low=0,high,mid;
    load();
    if(owner && size>0)owner[0]=0;
    if(faction)*faction=0;
    if(!(o=owner_row(reference)))return 0;
    for(high=owner_global_count-1;low<=high;){
        mid=(low+high)/2;
        if(owner_globals[mid].ref==reference){global=owner_pool+owner_globals[mid].name;break;}
        if(owner_globals[mid].ref<reference)low=mid+1;else high=mid-1;
    }
    if(aw_owner_holds && !aw_owner_holds(owner_pool+o->owner,o->faction,o->rank,global))return 0;
    if(owner && size>0)snprintf(owner,(size_t)size,"%s",owner_pool+o->owner);
    if(faction)*faction=o->faction;
    return 1;
}
/* ---- Traps (TRAPS-WHEN-OPENED-63; rules read in OpenMW 0.53, not copied: mwclass/door.cpp and container.cpp
 * activate, mwworld/actiontrap.cpp). A door or container whose reference names a trap spell (the T rows) casts it on
 * the one who opens it: the use does not open it then, the spell lands on the player (the trap object is no actor:
 * its Touch and Target effects on the player) and the trap is used up. The key that opens the lock disarms it. A
 * used-up or disarmed trap is the named fact "amiwind:trap:<reference>" = 1 (aw_state.h: saved with the world change
 * list, cleared by New Game). Cost: a binary search of at most 768 rows per use; nothing per frame. */
/* TELEKINESIS-EFFECT-73: 1 while the use of this moment lies past the use's own reach (through Telekinesis): a trap it
 * springs goes off at the object, not at the player (OpenMW 0.53 mwworld/actiontrap.cpp 20-27: cast on the trapped
 * object itself). The masters' traps reach at most 5 feet (110 game units, 1 for most), well inside the activation
 * distance (192), so the player at range takes none of it. */
static int trap_far;
int (*aw_trap_cast)(const char *spell);   /* aw_mwhost.c: the spell's ASPT row cast on the player; 1 landed */
static const hd_trap_t *trap_row(unsigned reference){
    int low=0,high,mid;
    load();high=trap_count-1;
    while(low<=high){
        mid=(low+high)/2;
        if(traps[mid].ref==reference)return &traps[mid];
        if(traps[mid].ref<reference)low=mid+1;else high=mid-1;
    }
    return NULL;
}
static void trap_fact(unsigned reference,char *id,int size){snprintf(id,size,"amiwind:trap:%u",reference);}
/* STATS-GYM-73 (aw_gym.h; aw_gym.c sets both, NULL elsewhere): the trap the gym sets on its own box, which is no trap
 * row of the data: its spell while armed (NULL: none), and its disarm (SPRUNG 0) or spring (1) told back to the gym,
 * which keeps whether it is armed, so no saved fact is written for it */
const char *(*aw_trap_extra)(unsigned reference);
void (*aw_trap_extra_gone)(unsigned reference,int sprung);
const char *AW_TrapSpell(unsigned reference){
    const hd_trap_t *t=trap_row(reference);char id[32];
    if(!t)return aw_trap_extra?aw_trap_extra(reference):NULL;
    trap_fact(reference,id,sizeof(id));
    return AW_StateGet(&aw_state,AW_GLOBAL,id)?NULL:trap_pool+trap_spell[t->spell];
}
void AW_TrapDisarm(unsigned reference){
    char id[32];
    if(!AW_TrapSpell(reference))return;
    if(!trap_row(reference)){if(aw_trap_extra_gone)aw_trap_extra_gone(reference,0);traps_disarmed++;return;}
    trap_fact(reference,id,sizeof(id));AW_StateSet(&aw_state,AW_GLOBAL,id,1);traps_disarmed++;
}
/* TRAPS-WHEN-OPENED-63 (aw_security.h; aw_security.c sets it, NULL in tests without it): the trap's sound, sprung or
 * disarmed by the key */
void (*aw_trap_sound)(unsigned reference,int sprung);
int AW_TrapSpring(unsigned reference){
    const char *spell=AW_TrapSpell(reference);char id[32];
    if(!spell)return 0;
    /* DBG-VANISH-72: the vanished player springs no trap: it stays armed, nothing of the game changes */
    if(sv.active && svs.clients && AW_Vanished(svs.clients[0].edict))return 0;
    if(!trap_row(reference)){if(aw_trap_extra_gone)aw_trap_extra_gone(reference,1);}   /* STATS-GYM-73: the gym's box */
    else {trap_fact(reference,id,sizeof(id));AW_StateSet(&aw_state,AW_GLOBAL,id,1);}
    if(trap_far)traps_sprung++;   /* TELEKINESIS-EFFECT-73: gone off at the object, nothing cast on the player */
    else if(aw_trap_cast && aw_trap_cast(spell))traps_sprung++;else traps_missed++;
    if(aw_trap_sound)aw_trap_sound(reference,1);   /* "Disarm Trap Fail" (OpenMW: the trap action's sound) */
    return 1;
}
void AW_TrapCounts(unsigned long out[4]){
    load();out[0]=(unsigned long)trap_count;out[1]=traps_sprung;out[2]=traps_disarmed;out[3]=traps_missed;
}
/* The locked door's way through (OpenMW apps/openmw/mwclass/door.cpp Door::activate, rule read, not copied): the
 * player who carries the door's key opens it ("<key> used to open lock", GMST sKeyUsed); else, in god mode (dbg god),
 * the player goes through and the message box says so (the maintainer, 25 October 2026: "it should throw a
 * rectangle box text: 'God mode used to enter a locked door'"). 1 = through, 0 = refused.
 * LOCKED-CONTAINERS-NEVER-OPEN-67: the one rule for every lock, a door's and a container's (OpenMW 0.53
 * mwclass/container.cpp Container::activate reads the same key, its unlock and its trap): KEY the key's record id
 * (NULL none), GOD the god mode notice. (Declared here, not in aw_hinged_door.h: the CHIM world's stage key reads
 * that header through chim_world.c.) */
#define AW_CONTAINER_GOD_TEXT "God mode used to open a locked container"   /* the door's words, said of a container */
/* DBG-VANISH-72: the vanished player goes through a lock as in god mode (not unlocked, no key, no pick, no crime) */
#define AW_DOOR_VANISH_TEXT "Vanish used to enter a locked door"
#define AW_CONTAINER_VANISH_TEXT "Vanish used to open a locked container"
extern int (*aw_lock_pass)(unsigned reference,const char *key);   /* aw_inventory.c container_open */
static int lock_rule(unsigned reference,const char *key,const char *god){
    edict_t *p;char text[160];aw_inventory_item_t item;
    load();      /* the GMST sKeyUsed line of the table */
    if(key && key[0] && AW_StateGet(&aw_state,AW_ITEM,key)>0){
        memset(&item,0,sizeof(item));
        snprintf(text,sizeof(text),"%s %s",AW_InventoryRead(key,&item) && item.name[0]?item.name:key,
                 key_used[0]?key_used:"used to open lock");
        AW_UISubtitle("",text,3);
        /* the key unlocks it for good (OpenMW 0.51 door.cpp: the reference is unlocked, its level kept for a Lock) */
        if(aw_object_lock)aw_object_lock(reference,0,0);
        /* and disarms its trap (OpenMW 0.53 door.cpp: "using a key disarms the trap"), with "Disarm Trap" */
        if(AW_TrapSpell(reference)){AW_TrapDisarm(reference);if(aw_trap_sound)aw_trap_sound(reference,0);}
        return 1;
    }
    p=sv.active && svs.clients?svs.clients[0].edict:NULL;
    if(p && ((int)p->v.flags&FL_GODMODE)){AW_UISubtitle("",god,4);return 1;}
    if(AW_Vanished(p)){AW_UISubtitle("",strstr(god,"container")?AW_CONTAINER_VANISH_TEXT:AW_DOOR_VANISH_TEXT,4);return 1;}
    return 0;
}
static int lock_pass(unsigned reference){
    const hd_lock_t *k=lock_row(reference);
    return lock_rule(reference,k && k->key?key_pool+k->key-1:NULL,AW_DOOR_GOD_TEXT);
}
/* LOCK-TRAP-PROMPT-WORDS-75: 1 while the player carries the key of door REFERENCE (its K row's), as lock_rule asks it
 * on the use; nothing changed */
static int key_carried(unsigned reference){
    const hd_lock_t *k=lock_row(reference);
    return k && k->key && AW_StateGet(&aw_state,AW_ITEM,key_pool+k->key-1)>0;
}
/* LOCK-TRAP-PROMPT-WORDS-75 (aw_security.h; aw_security.c sets it, NULL: the locked sound alone): the player's use
 * refused by a door's lock, after its sound (a lockpick readied, their list, or the line that none is carried: an
 * AmiWind adaptation); never for a script's Activate, a story lock or god mode */
void (*aw_door_lock_refused)(unsigned reference);
static int door_player;   /* the use of this moment is the player's use key (use(), AW_HingedDoorLoadLock) */
/* LOCKED-CONTAINERS-NEVER-OPEN-67 (aw_inventory.c container_open through aw_lock_pass): a locked container opens for
 * the key the player carries (unlocked for good, its trap disarmed), in god mode, and with dbg doorlocks off */
static int container_lock_pass(unsigned reference,const char *key){
    return !door_locks || lock_rule(reference,key,AW_CONTAINER_GOD_TEXT);
}
/* aw_scene.c (through aw_load_door_lock): a load door's lock. USE 0: 1 when it is locked now (the prompt says
 * Locked). USE 1, the player's use: 1 = refused (the LockedDoor sound to the player), 0 = through (unlocked, the
 * key, god mode, dbg doorlocks off). USE 2 (TELEKINESIS-EFFECT-73): the player's use at range, the same, its trap going
 * off at the door. USE 3 (LOCK-TRAP-PROMPT-WORDS-75): a script's Activate, as 1 without the player's own refusal
 * (aw_door_lock_refused: no lockpick readied, no line). A script's Lock / Unlock counts (aw_object_lock_level). */
int AW_HingedDoorLoadLock(unsigned reference,int use){
    int level=AW_HingedDoorOriginalLock(reference),sprung;
    if(level<0)level=0;
    if(aw_object_lock_level)level=aw_object_lock_level(reference,level);
    if(level>0 && door_locks){
        if(!use)return 1;
        if(!lock_pass(reference)){
            AW_HingedDoorLockedSound();
            /* LOCK-TRAP-PROMPT-WORDS-75: the player's use (not a script's, USE 3) */
            if(use!=3 && aw_door_lock_refused)aw_door_lock_refused(reference);
            return 1;
        }
    }else if(!use)return 0;
    /* a trapped load door springs its trap instead of taking the player through (TRAPS-WHEN-OPENED-63) */
    trap_far=use==2;sprung=AW_TrapSpring(reference);trap_far=0;
    return sprung;
}
/* TELEKINESIS-EFFECT-73 (aw_inventory.c through aw_trap_spring_far): a container's trap sprung at range */
static int trap_spring_far(unsigned reference){
    int sprung;
    trap_far=1;sprung=AW_TrapSpring(reference);trap_far=0;
    return sprung;
}
static int sound_entity(const hd_door_t *d){return d->edict?d->edict:MAX_EDICTS+(int)(d-placed);}
static void play(hd_door_t *d,int sample){
    sfx_t *s;
    S_StopSound(sound_entity(d),HD_CHANNEL);d->sounding=0;
    if(sample<0 || sample>=sound_count || !Cvar_VariableValue("aw_door_sounds"))return;
    s=S_PrecacheSound(sounds[sample].path);if(!s)return;
    S_StartSound(sound_entity(d),HD_CHANNEL,s,d->origin,sounds[sample].volume,1);d->sounding=1;
}
static void pose(hd_door_t *d,float amount){
    float yaw=d->closed-amount;edict_t *e;
    if(d->edict){
        e=EDICT_NUM(d->edict);
        if(e->free)return;
        e->v.angles[1]=yaw;SV_LinkEdict(e,false);
    }else if(aw_chim_door_yaw)aw_chim_door_yaw(d->pid,yaw);
}
/* The door's own collision, nothing else: 1 and *tr when it is there. */
static int clip(hd_door_t *d,vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,trace_t *tr){
    edict_t *e;
    memset(tr,0,sizeof(*tr));tr->fraction=1;VectorCopy(end,tr->endpos);
    if(d->edict){
        e=EDICT_NUM(d->edict);
        if(e->free || !e->v.modelindex || e->v.solid!=SOLID_BSP)return 0;
        *tr=SV_ClipMoveToEntity(e,start,mins,maxs,end);return 1;
    }
    return aw_chim_door_clip && aw_chim_door_clip(d->pid,start,mins,maxs,end,tr);
}
/* The edict number of the player or solid actor near it that the door's
 * present pose overlaps, 0 for none. */
static int overlaps(hd_door_t *d){
    int i,k;edict_t *e;trace_t tr;float reach;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || i==d->edict || (e->v.solid!=SOLID_SLIDEBOX && e->v.solid!=SOLID_BBOX) ||
           e->v.movetype==MOVETYPE_NOCLIP || AW_Vanished(e))continue;   /* the vanished player holds no door (DBG-VANISH-72) */
        reach=d->radius+(e->v.maxs[0]>e->v.maxs[1]?e->v.maxs[0]:e->v.maxs[1])+1;
        for(k=0;k<2;k++)if(fabs(e->v.origin[k]-d->origin[k])>reach)break;
        if(k<2)continue;
        if(clip(d,e->v.origin,e->v.mins,e->v.maxs,e->v.origin,&tr) && (tr.startsolid || tr.allsolid))return i;
    }
    return 0;
}
static int is_player(int n){return n>0 && svs.clients && svs.clients[0].edict && EDICT_NUM(n)==svs.clients[0].edict;}
void AW_HingedDoorTick(double seconds){
    int i,who;hd_door_t *d;float next,old;
    if(sv.active)AW_TrackTick();          /* the animated objects (aw_trackplay.c): nothing in a room without them */
    if(mover_pending)movers_pending();   /* WORLD-BUTTONS-62: a moved mover loaded again goes where it was left */
    if(!moving || !sv.active)return;
    if(seconds>.1)seconds=.1;
    if(seconds<=0)return;
    for(i=0;i<placed_count;i++){
        d=&placed[i];if(!d->dir)continue;
        old=d->amount;next=old+d->dir*(float)seconds*AW_HINGE_DEGREES_PER_SECOND;
        if(next<0)next=0;
        if(next>AW_HINGE_OPEN_DEGREES)next=AW_HINGE_OPEN_DEGREES;
        pose(d,next);
        if((who=overlaps(d))!=0){
            pose(d,old);
            /* Somebody already inside the old pose (noclip, a spawn): turning on may free them. */
            if(!overlaps(d)){
                if(d->sounding){S_StopSound(sound_entity(d),HD_CHANNEL);d->sounding=0;}
                /* the player in its swing: said once per hold (AW_HINGE_HELD_TEXT) */
                if(is_player(who) && !d->held){d->held=1;AW_UISubtitle("",AW_HINGE_HELD_TEXT,3);}
                continue;
            }
            pose(d,next);
        }
        d->held=0;
        d->amount=next;
        if(next<=0 || next>=AW_HINGE_OPEN_DEGREES){
            d->dir=0;d->sounding=0;moving--;
            if(next<=0)story(d->ref,AW_HINGE_STORY_CLOSED);
        }
    }
}
static int near_eye(const hd_door_t *d,const vec3_t eye,float reach){
    vec3_t delta;float r=reach+d->radius;
    VectorSubtract(d->origin,eye,delta);
    return DotProduct(delta,delta)<r*r;
}
/* The door under the crosshair: the first thing a point trace from the eye
 * meets within reach (actors and other objects in front hide it). */
/* HUD-TEXTS-OVERLAP-67: where aimed() met its door along the view (map units from the eye), for the one focus a frame
 * (aw_scene.c focus_kind weighs it against an actor's box, an item and a load door) */
static float aimed_at=-1;
/* REACH: the use's HD_REACH (aimed); a Target spell's bolt asks the whole of its flight along the same line
 * (AW_HingedDoorInLine, OPEN-SPELL-TARGET-BOLT-LOCKS-70) */
static hd_door_t *aimed_in(float reach){
    edict_t *p;vec3_t eye,end,forward,right,up;trace_t tr,own;int i;hd_door_t *d,*best=NULL;float nearest;
    aimed_at=-1;
    if(!placed_count || !sv.active || !svs.clients)return NULL;
    p=svs.clients[0].edict;if(!p || p->v.movetype!=MOVETYPE_WALK)return NULL;
    VectorAdd(p->v.origin,p->v.view_ofs,eye);eye[2]-=AW_MoveEyeDrop(p);
    for(i=0;i<placed_count && !near_eye(&placed[i],eye,reach);i++);
    if(i==placed_count)return NULL;
    AngleVectors(cl.viewangles,forward,right,up);VectorMA(eye,reach,forward,end);
    tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NORMAL,p);
    if(tr.startsolid || tr.fraction>=1)return NULL;
    nearest=tr.fraction+.5f/reach;
    for(;i<placed_count;i++){
        d=&placed[i];
        if(!near_eye(d,eye,reach))continue;
        if(d->edict){if(tr.ent==EDICT_NUM(d->edict)){aimed_at=tr.fraction*reach;return d;}continue;}
        if(tr.ent!=sv.edicts || !clip(d,eye,vec3_origin,vec3_origin,end,&own))continue;
        if(own.fraction<1 && own.fraction<=nearest){best=d;nearest=own.fraction;}
    }
    if(best)aimed_at=nearest*reach;
    return best;
}
/* TELEKINESIS-EFFECT-73 (aw_activate.h AW_TelekinesisReach): the map units the player's Telekinesis adds to the use's
 * reach now, 0 without it; aw_scene.c sets it through aw_hinged_reach with the frame's one focus */
static float use_extra;
static void reach_extra(float extra){use_extra=extra>0?extra:0;}
static hd_door_t *aimed(void){return aimed_in(HD_REACH+use_extra);}
float AW_HingedDoorAimDistance(void){return aimed()?aimed_at:-1;}
static int door_lock_of(hd_door_t *d,unsigned *reference,float origin[3],char *name,int size,int *level,int *original,
                        int *story_lock);
/* OPEN-SPELL-TARGET-BOLT-LOCKS-70 (aw_security.h): the hinged door in the line of the view within REACH, for a Target
 * spell's bolt; *DISTANCE where the line meets it */
int AW_HingedDoorInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size,int *level,
                        int *original,int *story_lock){
    hd_door_t *d=aimed_in(reach);
    if(!d)return 0;
    if(distance)*distance=aimed_at;
    return door_lock_of(d,reference,origin,name,size,level,original,story_lock);
}
/* LOCKPICK-OPEN-67 (aw_security.h): the hinged door under the crosshair, for a pick, a probe or a Touch Open */
int AW_HingedDoorAimed(unsigned *reference,float origin[3],char *name,int size,int *level,int *original,int *story_lock){
    return door_lock_of(aimed(),reference,origin,name,size,level,original,story_lock);
}
static int door_lock_of(hd_door_t *d,unsigned *reference,float origin[3],char *name,int size,int *level,int *original,
                        int *story_lock){
    const hd_row_t *r;int o;
    if(!d)return 0;
    r=&rows[d->row];o=original_lock(d->row);
    if(reference)*reference=d->ref;
    if(origin)VectorCopy(d->origin,origin);
    if(name && size>0)snprintf(name,(size_t)size,"%s",bases[r->base].name[0]?bases[r->base].name:"Door");
    if(original)*original=o;
    if(level)*level=aw_object_lock_level?aw_object_lock_level(d->ref,o):o;
    if(story_lock)*story_lock=story(d->ref,AW_HINGE_STORY_LOCK)>=0;   /* the census hall door: the opening holds it */
    return 1;
}
/* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74 (aw_hinged_door.h): the hinged door a move of a box meets first, for the debug
 * walker. Read only: use_door's own reading of the lock and the trap, none of its acts (no use, words, unlock or trap) */
int AW_HingedDoorInWay(const float start[3],const float mins[3],const float maxs[3],const float end[3],
                       aw_hinged_way_t *out){
    hd_door_t *d,*best=NULL;trace_t tr;vec3_t s,lo,hi,e;float nearest=1,f,reach;int i,k,s_lock;const hd_lock_t *row;
    const char *trap;edict_t *p;
    memset(out,0,sizeof(*out));
    if(!sv.active || !placed_count)return 0;
    VectorCopy(start,s);VectorCopy(mins,lo);VectorCopy(maxs,hi);VectorCopy(end,e);
    /* only the doors whose leaf can reach the move: its length (flat, at most) and the box's size */
    reach=(float)(fabs(e[0]-s[0])+fabs(e[1]-s[1]))+hi[0]-lo[0]+hi[1]-lo[1]+1;
    for(i=0;i<placed_count;i++){
        d=&placed[i];
        for(k=0;k<2 && fabs(d->origin[k]-s[k])<=d->radius+reach;k++);
        if(k<2 || !clip(d,s,lo,hi,e,&tr))continue;
        f=tr.startsolid || tr.allsolid?0:tr.fraction;
        if(f<nearest){best=d;nearest=f;}
    }
    if(!best)return 0;
    d=best;
    out->reference=d->ref;VectorCopy(d->origin,out->origin);out->fraction=nearest;
    out->amount=d->amount;out->dir=d->dir;out->held=d->held;
    door_lock_of(d,NULL,NULL,out->name,(int)sizeof(out->name),&out->level,&out->original,&out->story_lock);
    s_lock=story(d->ref,AW_HINGE_STORY_LOCK);
    out->locked=locked(d);
    row=lock_row(d->ref);
    if(row && row->key)snprintf(out->key,sizeof(out->key),"%s",key_pool+row->key-1);
    out->key_carried=out->key[0] && AW_StateGet(&aw_state,AW_ITEM,out->key)>0;
    p=svs.clients?svs.clients[0].edict:NULL;
    /* use_door's order: the story's lock holds for everyone; any other lock lets the key, god mode or vanish through */
    out->passes=!out->locked || (s_lock<0 && (out->key_carried || (p && ((int)p->v.flags&FL_GODMODE)) || AW_Vanished(p)));
    /* an armed trap the use springs (use_door, TRAPS-WHEN-OPENED-63); the key of a locked door disarms it first */
    trap=AW_TrapSpell(d->ref);
    if(trap){snprintf(out->trap,sizeof(out->trap),"%s",trap);out->trapped=!(out->locked && out->key_carried);}
    return 1;
}
int AW_HingedDoorPose(unsigned reference,float *amount,int *dir,int *held){
    int i;
    if(!sv.active)return 0;
    for(i=0;i<placed_count;i++){
        if(placed[i].ref!=reference)continue;
        *amount=placed[i].amount;*dir=placed[i].dir;*held=placed[i].held;
        return 1;
    }
    return 0;
}
/* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74 (aw_hinged_door.h). Read only. */
int AW_HingedDoorBox(unsigned reference,float centre[3],float axis[3][3]){
    int i,j,k,index;hd_door_t *d;edict_t *e;float origin[3],mins[3],maxs[3],rot[3][3],mid[3],half[3],s,c;
    if(!reference || !sv.active)return 0;
    for(i=0;i<placed_count && placed[i].ref!=reference;i++);
    if(i==placed_count)return 0;
    d=&placed[i];
    if(d->edict){
        e=EDICT_NUM(d->edict);index=(int)e->v.modelindex;
        if(e->free || index<=0 || index>=MAX_MODELS || !sv.models[index])return 0;
        VectorCopy(e->v.origin,origin);VectorCopy(sv.models[index]->mins,mins);VectorCopy(sv.models[index]->maxs,maxs);
        Q_SinCosDeg(e->v.angles[1],&s,&c);   /* the table sine, never the C library's (ENGINE-FPU-UNIMPL-31) */
        rot[0][0]=c;rot[0][1]=-s;rot[0][2]=0;rot[1][0]=s;rot[1][1]=c;rot[1][2]=0;rot[2][0]=rot[2][1]=0;rot[2][2]=1;
    }else if(!aw_chim_door_model || !aw_chim_door_model(d->pid,origin,mins,maxs,rot))return 0;
    for(k=0;k<3;k++){
        if(!(maxs[k]>=mins[k]))return 0;
        mid[k]=(mins[k]+maxs[k])*.5f;half[k]=(maxs[k]-mins[k])*.5f;
    }
    for(j=0;j<3;j++){
        centre[j]=origin[j]+rot[j][0]*mid[0]+rot[j][1]*mid[1]+rot[j][2]*mid[2];
        for(k=0;k<3;k++)axis[k][j]=rot[j][k]*half[k];
    }
    return 1;
}
/* Object state (v0.0.51, aw_mwhost.c sets it; NULL without the scripts): 1 when a script that reads OnActivate
 * takes the use of the door REFERENCE (the original's rule); it opens on the script's Activate. */
int (*aw_hinged_intercept)(unsigned reference);
static int use_door(hd_door_t *d,int force);
/* TELEKINESIS-EFFECT-73 (aw_mwhost.c sets it: aw_magic.c AW_MagicGlow; NULL in fixtures without the looks): the glow of
 * effect MGEF's colour over the box MINS..MAXS for SECONDS */
int (*aw_door_glow)(const float mins[3],const float maxs[3],int mgef,float seconds);
/* the door's box in the running map: its edict's, else its placement's reach around its point */
static void door_box(const hd_door_t *d,vec3_t lo,vec3_t hi){
    int k;
    if(d->edict){VectorCopy(EDICT_NUM(d->edict)->v.absmin,lo);VectorCopy(EDICT_NUM(d->edict)->v.absmax,hi);return;}
    for(k=0;k<3;k++){lo[k]=d->origin[k]-d->radius;hi[k]=d->origin[k]+d->radius;}
}
static int use(int force){
    hd_door_t *d=aimed();int done;
    if(!d)return 0;
    if(!force && aw_hinged_intercept && aw_hinged_intercept(d->ref))return 1;
    /* TELEKINESIS-EFFECT-73: used past the use's own reach (the effect's longer one), the door glows in the effect's
     * colour for a second, whatever comes of the use, a lock included (OpenMW 0.53 mwclass/door.cpp 125-139), and a trap
     * it springs goes off at it */
    if(!force && aimed_at>HD_REACH){   /* aw_activate.h AW_UseAtRange's rule: strictly farther */
        vec3_t lo,hi;
        door_box(d,lo,hi);
        if(aw_door_glow)aw_door_glow(lo,hi,AW_EFFECT_TELEKINESIS,1.0f);
        trap_far=1;
    }
    door_player=!force;done=use_door(d,force);door_player=0;trap_far=0;
    return done;
}
/* A script's Activate on a placed door (aw_mwhost.c): its own use, locks kept. 0 when REFERENCE is no door here. */
int AW_HingedDoorActivate(unsigned reference){
    int i;
    for(i=0;i<placed_count;i++)if(placed[i].ref==reference)return use_door(&placed[i],0);
    return 0;
}
static int use_door(hd_door_t *d,int force){
    const hd_row_t *r=&rows[d->row];const hd_base_t *b=&bases[r->base];
    /* the story's lock (the census hall door) holds for everyone; any other lock lets the key or god mode through */
    if(!force && locked(d)){
        int held=story(d->ref,AW_HINGE_STORY_LOCK)>=0;
        if(held || !lock_pass(d->ref)){
            play(d,locked_sound);story(d->ref,AW_HINGE_STORY_REFUSED);
            /* LOCK-TRAP-PROMPT-WORDS-75: the player's use on a lock a pick can work (never the story's) */
            if(door_player && !held && aw_door_lock_refused)aw_door_lock_refused(d->ref);
            return 1;
        }
    }
    /* a trapped door springs its trap instead of opening (TRAPS-WHEN-OPENED-63; a script's own Activate as well) */
    if(!force && !d->dir && d->amount<=0 && AW_TrapSpring(d->ref))return 1;
    if(!d->dir){d->dir=d->amount>0?-1:1;moving++;}
    else d->dir=(signed char)-d->dir;
    d->held=0;
    if(aw_door_open)aw_door_open(d->ref,d->dir>0);    /* where it goes, kept across maps and saves */
    if(d->dir>0)story(d->ref,AW_HINGE_STORY_OPEN);
    play(d,d->dir>0?b->open:b->close);
    return 1;
}
int AW_HingedDoorUse(void){return use(0);}
/* DOOR-TRAPS-NOT-SPRUNG-55: the door the last hint named (AW_DoorFocus with reference 0): its reference, whether it is
 * locked now and the lock level the box shows */
static unsigned hint_ref;static int hint_locked,hint_level;
/* LOCK-TRAP-PROMPT-WORDS-75 (the maintainer's wording, 18 December 2026): the key first and one word, as every other
 * prompt: "E: Open" and "E: Close" (before, "Open: E" and "Close: E"); a locked or trapped door by the lock's rules
 * (aw_security.c AW_SecurityLockPrompt: "E: Unlock" with its key carried, the attack key's "Pick lock" or "Disarm trap"
 * with the tool readied), the status line under it saying what is locked or trapped (before, "Locked" alone). A lock the
 * opening's story holds (the census hall door) reads "E: Open": no key or pick works it. */
int AW_HingedDoorHint(const char **name,const char **action){
    static char line[48];
    hd_door_t *d=aimed();const hd_row_t *r;const char *word;int lock,trap,held;
    hint_ref=0;hint_locked=hint_level=0;
    if(!d)return 0;
    r=&rows[d->row];
    *name=bases[r->base].name[0]?bases[r->base].name:"Door";
    word=d->dir>0 || (!d->dir && d->amount>0)?"Close":"Open";
    lock=locked(d);trap=AW_TrapSpell(d->ref)!=NULL;held=story(d->ref,AW_HINGE_STORY_LOCK)>=0;
    /* the use key's name as bound (no fixed key letter in a player's text, tests/test_tutorial_texts.py) */
    *action=AW_SecurityLockPrompt(lock && !held,trap && !held,lock && !held && key_carried(d->ref),word,line,
                                  sizeof(line))>=0?line:word;
    hint_ref=d->ref;hint_locked=lock;
    /* the data's own level (0 for a door locked by its key alone) or the one a script or a pick left */
    hint_level=aw_object_lock_level?aw_object_lock_level(d->ref,r->lock):r->lock;
    return 1;
}
/* DOOR-TRAPS-NOT-SPRUNG-55 (aw_scene.c through aw_door_focus: the Morrowind name-label style's box): what the focus box
 * says of a door, as the original's door tooltip (OpenMW 0.53 apps/openmw/mwclass/door.cpp getToolTipInfo 282-291,
 * read, not copied): its lock level while it is locked and the level is above 0 (a door locked by its key alone shows
 * none, as the tooltip's level 0), and that it is trapped while its trap is armed, whatever the player's Security (the
 * tooltip asks no skill). A trapped container's box said so since v0.0.70-dev2 (aw_inventory.c AW_PlacedFocus); a
 * door's box held only its name. REFERENCE: a load door's; 0 the hinged door the frame's hint named
 * (AW_HingedDoorHint). Bit 1 locked now (*LEVEL the level shown, 0 none), bit 2 trapped, bit 4 (with bit 1) the player
 * carries its key (LOCK-TRAP-PROMPT-WORDS-75: the load door's "E: Unlock", aw_scene.c). Cost: the lock and trap rows'
 * binary searches and one named fact, only while a door has the focus in that style; no file read. */
int AW_DoorFocus(unsigned reference,int *level);
int AW_DoorFocus(unsigned reference,int *level){
    int flags=0,shown=0,i;const hd_lock_t *k;
    if(!reference){
        if(!(reference=hint_ref)){if(level)*level=0;return 0;}
        if(hint_locked){flags|=1;shown=hint_level;}
    }else if((i=door_row(reference))>=0){   /* a hinged door by its reference (dbg door security): the placed one's lock */
        for(i=0;i<placed_count && placed[i].ref!=reference;i++){}
        if(i<placed_count && locked(&placed[i])){
            int data=rows[placed[i].row].lock;
            flags|=1;shown=aw_object_lock_level?aw_object_lock_level(reference,data):data;
        }
    }else if(AW_HingedDoorLoadLock(reference,0)){
        k=lock_row(reference);shown=k?k->lock:0;
        if(aw_object_lock_level)shown=aw_object_lock_level(reference,shown);
        flags|=1;
    }
    if(AW_TrapSpell(reference))flags|=2;
    if((flags&1) && key_carried(reference))flags|=4;   /* LOCK-TRAP-PROMPT-WORDS-75: "E: Unlock" (aw_scene.c) */
    if(level)*level=(flags&1) && shown>0?shown:0;
    return flags;
}
static hd_door_t *add(unsigned reference,int row,const float *origin,float radius,float yaw){
    hd_door_t *d;
    if(placed_count>=HD_PLACED){overflow++;return NULL;}
    d=&placed[placed_count++];memset(d,0,sizeof(*d));
    d->ref=reference;d->row=row;VectorCopy(origin,d->origin);d->radius=radius;d->closed=yaw;
    return d;
}
static void mover_drop(int i);
void AW_HingedDoorMapBegin(void){
    int i;
    load();placed_count=moving=overflow=0;
    for(i=mover_count-1;i>=0;i--){
        /* MWSCRIPT-ROTATE-NO-ENTITY-59: an adopted row at its start, or one whose script sets it back now and then, goes */
        if(movers[i].adopted && (!MOVED(&movers[i]) || movers[i].oscillates)){mover_drop(i);continue;}
        movers[i].pid=0;movers[i].loaded=0;movers[i].since=0;   /* placed again as the new map's chunks load */
    }
}
/* ---- Scripted movers (WORLD-BUTTONS-62). The Ghostgate's switches (scripts GG_OpenGate1/2) raise their
 * portcullis with "ex_gg_portcullis_01"->MoveWorld z 70 for three seconds and put it back with SetAtStart; in the
 * CHIM world the portcullis is a placement without an entity, so the script's move had nothing to move. The rule
 * (OpenMW 0.51 transformationextensions.cpp OpMoveWorld, OpSetAtStart): the reference itself moves, its drawing and
 * collision with it, and SetAtStart puts it back at its placed position. Cost: a binary search of at most 128 rows
 * per placement loaded (only while the table has rows), and per moving frame one pass over the loaded chunks'
 * records of that pid; its efrags are relinked every AW_MOVER_RELINK units of travel and at the end. */
static int mover_find(unsigned reference){
    int low=0,high,mid;
    load();high=mover_count-1;
    while(low<=high){
        mid=(low+high)/2;
        if(movers[mid].ref==reference)return mid;
        if(movers[mid].ref<reference)low=mid+1;else high=mid-1;
    }
    return -1;
}
int AW_MoverCount(void){load();return mover_count;}
int AW_MoverMoved(void){
    int i,n=0;
    for(i=0;i<mover_count;i++)if(MOVED(&movers[i]))n++;
    return n;
}
/* The frames' door hook for a mover (through AW_HingedDoorPlacement): 1, the placement keeps its pid; one that has
 * moved is put where the scripts left it on the next tick (the record is still being read now). */
int AW_MoverPlacement(unsigned pid,unsigned reference){
    int i;
    if(!mover_count && loaded)return 0;
    if((i=mover_find(reference))<0)return 0;
    movers[i].pid=pid;movers[i].loaded=1;
    if(MOVED(&movers[i])){movers[i].since=-1;mover_pending=1;}
    return 1;
}
static void mover_place(hd_mover_t *m,const float *d,int relink){
    if(m->loaded && aw_chim_place_shift)aw_chim_place_shift(m->pid,d,relink);
}
static int mover_turn(hd_mover_t *m,const float *d,float *now){
    return m->loaded && aw_chim_place_turn?aw_chim_place_turn(m->pid,d,now):0;
}
/* MWSCRIPT-ROTATE-NO-ENTITY-59: an adopted row for REFERENCE in its place in the ascending order (its index), -1 when
 * the adopted rows are full and none can make room (counted) */
static int mover_evict(void);
static int mover_insert(unsigned reference){
    int at=0,i;
    if(adopted_count>=HD_ADOPTED && !mover_evict()){adopted_refused++;return -1;}
    while(at<mover_count && movers[at].ref<reference)at++;
    for(i=mover_count;i>at;i--)movers[i]=movers[i-1];
    memset(&movers[at],0,sizeof(movers[0]));movers[at].ref=reference;movers[at].adopted=1;
    mover_count++;adopted_count++;adopted_made++;
    return at;
}
static void mover_drop(int i){
    if(!movers[i].adopted)return;
    for(;i+1<mover_count;i++)movers[i]=movers[i+1];
    mover_count--;adopted_count--;adopted_dropped++;
}
/* MWSCRIPT-ROTATE-NO-ENTITY-59, the outdoor half (v0.0.70): the adopted rows are full (a walk through the streamed
 * towns adopts every swinging sign and lantern it passes: Vivec's cantons draw 80, the Ashlander camps 32 each, and the
 * rows went only at a map change). One row makes room, the first of the best kind: one whose placement nothing loaded
 * draws now and whose pose is its script's passing state or its start; else one at its start; else one its script sets
 * back now and then (an oscillating one), put back at its start first, as its script does every few seconds (a sign's
 * swing is two degrees). A row a script moved for good (a plague rock, kept with the game) is never one. 1 made room. */
static int mover_evict(void){
    int i,best=-1,rank=0,r;float at[3];
    for(i=0;i<mover_count && rank<3;i++){
        hd_mover_t *m=&movers[i];
        if(!m->adopted || (MOVED(m) && !m->oscillates))continue;
        if(!m->loaded || !aw_chim_place_origin || !aw_chim_place_origin(m->pid,at))r=3;
        else r=MOVED(m)?1:2;
        if(r>rank){rank=r;best=i;}
    }
    if(best<0)return 0;
    if(rank==1)AW_MoverAtStart(movers[best].ref);
    mover_drop(best);
    return 1;
}
/* MWSCRIPT-ROTATE-NO-ENTITY-59 (OpenMW 0.53 transformationextensions.cpp: a script moves and turns any reference of the
 * loaded cell): 1 when REFERENCE is a mover now: an M row, an adopted row, or a placement the loaded CHIM room or, since
 * the outdoor half, the loaded frame draws (the one nearest NEAR, map units; NULL: the first, in a room only), which
 * becomes an adopted row. 0 none (nothing draws it here, the adopted rows are full). An adopted row whose placement is
 * not known here yet (a saved game's row, read before its room or chunk loaded) is found the same way, then stands
 * where it was left. Cost: the row's binary search; a placement not a row yet, one search of the room's placements
 * once a room load, or of the frame's (chim_room.c ChimFrame_Adopt: the owned records about NEAR, one small read each,
 * a few searches a frame), each kept (chim_room.c). */
int AW_MoverAdopt(unsigned reference,const float *near);
int AW_MoverAdopt(unsigned reference,const float *near){
    unsigned pid=0;int i;
    if(!reference)return 0;
    if((i=mover_find(reference))>=0){
        if(movers[i].adopted && !movers[i].loaded && near && aw_chim_place_adopt && aw_chim_place_adopt(reference,near,&pid)){
            movers[i].pid=pid;movers[i].loaded=1;
            if(MOVED(&movers[i])){movers[i].since=-1;mover_pending=1;}
        }
        return 1;
    }
    if(!aw_chim_place_adopt || !aw_chim_place_adopt(reference,near,&pid) || (i=mover_insert(reference))<0)return 0;
    movers[i].pid=pid;movers[i].loaded=1;
    return 1;
}
/* the adopted rows now, made, refused (full) and dropped since the start (dbg mwscript and the tests) */
int AW_MoverAdoptedCounts(unsigned long out[4]);
int AW_MoverAdoptedCounts(unsigned long out[4]){
    out[0]=(unsigned long)adopted_count;out[1]=adopted_made;out[2]=adopted_refused;out[3]=adopted_dropped;
    return adopted_count;
}
static void movers_pending(void){
    int i;
    mover_pending=0;
    for(i=0;i<mover_count;i++)if(movers[i].since<0){
        movers[i].since=0;
        if(movers[i].turn[0] || movers[i].turn[1] || movers[i].turn[2])mover_turn(&movers[i],movers[i].turn,NULL);
        mover_place(&movers[i],movers[i].shift,1);
    }
}
/* Rotate / RotateWorld (WORLD-BUTTONS-62 part 2; OpenMW 0.51 transformationextensions.cpp OpRotate, OpRotateWorld):
 * the mover turns by D (Quake angles, as aw_mwhost.c turns an entity). 1 when it is a mover. */
/* ROUTE-SWITCH-PRESS-77: the scripted moves that moved a mover (a shift, a turn, a SetAtStart that put it back), counted
 * since the game started; a waypoint walk's USE waits until it no longer grows (aw_interact.c movers_frame) */
static unsigned long mover_motion;
unsigned long AW_MoverMotion(void){return mover_motion;}
int AW_MoverTurn(unsigned reference,const float *d){
    int i;hd_mover_t *m;
    if((i=mover_find(reference))<0)return 0;
    if(d[0] || d[1] || d[2])mover_motion++;
    m=&movers[i];
    VectorAdd(m->turn,d,m->turn);
    if(m->since>=0)mover_turn(m,d,NULL);
    return 1;
}
/* SetAngle (OpenMW OpSetAngle): Quake angle K of the mover to VALUE; needs its placement loaded (its angle now).
 * 1 when done. */
int AW_MoverSetAngle(unsigned reference,int k,float value){
    int i;hd_mover_t *m;float now[3],d[3]={0,0,0};
    if(k<0 || k>2 || (i=mover_find(reference))<0)return 0;
    m=&movers[i];
    if(m->since<0)movers_pending();
    if(!mover_turn(m,d,now))return 0;
    d[k]=value-now[k];
    return AW_MoverTurn(reference,d);
}
int AW_MoverShift(unsigned reference,const float *d){
    int i,relink;hd_mover_t *m;
    if((i=mover_find(reference))<0)return 0;
    if(d[0] || d[1] || d[2])mover_motion++;   /* ROUTE-SWITCH-PRESS-77 */
    m=&movers[i];
    VectorAdd(m->shift,d,m->shift);
    if(m->since<0)return 1;   /* loaded, not yet placed: the pending pass puts it at the whole shift */
    m->since+=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
    relink=m->since>=AW_MOVER_RELINK;if(relink)m->since=0;
    mover_place(m,d,relink);
    return 1;
}
/* WORLD-BUTTONS-62 round two: where mover REFERENCE stands now (its loaded placement, map units); 1 found */
int AW_MoverOrigin(unsigned reference,float *out){
    int i;
    if((i=mover_find(reference))<0)return 0;
    if(movers[i].since<0)movers_pending();
    return movers[i].loaded && aw_chim_place_origin?aw_chim_place_origin(movers[i].pid,out):0;
}
/* MWSCRIPT-ROTATE-NO-ENTITY-59 (GetAngle, OpenMW OpGetAngle): the Quake angles mover REFERENCE stands at now (its loaded
 * placement); 1 found. A turn of nothing through the turn hook, as SetAngle reads them. */
int AW_MoverAngles(unsigned reference,float *out);
int AW_MoverAngles(unsigned reference,float *out){
    int i;float d[3]={0,0,0};
    if((i=mover_find(reference))<0)return 0;
    if(movers[i].since<0)movers_pending();
    return mover_turn(&movers[i],d,out);
}
/* MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 / MWSCRIPT-ROTATE-NO-ENTITY-59: WHO stands on or touches placement REFERENCE
 * (OpenMW 0.53 worldimp.cpp 2369-2463 getPlayerStandingOn, getActorStandingOn, getPlayerCollidingWith,
 * hurtStandingActors, hurtCollidingActors: the physics' record of the actors standing on the object or colliding with
 * it). The placement: a mover's, else the one the loaded CHIM room draws nearest NEAR (map units, NULL the first), or
 * the loaded frame draws at NEAR (no adopted row: the lava pools alone are hundreds; outdoors they are the lava liquid,
 * no placement, so their searches miss once a chunk load), tested by its own collision and nothing else (aw_chim_door_clip:
 * the placed collision path every move takes). STANDING: WHO's box swept HD_STAND_PROBE map units down meets it from
 * above (a floor under the feet); otherwise WHO's box grown by a unit overlaps it (a contact from any side, the top
 * included). 0 for WHO free or nothing that draws it here. Cost: a binary search, a placement not a row yet one search
 * of the room once a load (chim_room.c keeps it), one trace against that placement alone. */
#define HD_STAND_PROBE 2.f
int AW_PlacementTouches(unsigned reference,const float *near,edict_t *who,int standing);
int AW_PlacementTouches(unsigned reference,const float *near,edict_t *who,int standing){
    int i,k;unsigned pid=0;trace_t tr;vec3_t lo,hi,end;
    if(!reference || !who || who->free || !aw_chim_door_clip)return 0;
    if((i=mover_find(reference))>=0){
        if(movers[i].since<0)movers_pending();
        if(!movers[i].loaded)return 0;
        pid=movers[i].pid;
    }else if(!aw_chim_place_adopt || !aw_chim_place_adopt(reference,near,&pid))return 0;
    memset(&tr,0,sizeof(tr));tr.fraction=1;
    if(standing){
        VectorCopy(who->v.origin,end);end[2]-=HD_STAND_PROBE;VectorCopy(end,tr.endpos);
        if(!aw_chim_door_clip(pid,who->v.origin,who->v.mins,who->v.maxs,end,&tr))return 0;
        return !tr.startsolid && tr.fraction<1 && tr.plane.normal[2]>0.7f;
    }
    for(k=0;k<3;k++){lo[k]=who->v.mins[k]-1;hi[k]=who->v.maxs[k]+1;}
    VectorCopy(who->v.origin,tr.endpos);
    if(!aw_chim_door_clip(pid,who->v.origin,lo,hi,who->v.origin,&tr))return 0;
    return tr.startsolid || tr.allsolid;
}
/* SETPOS-MOVER-NO-ENTITY-68 (v0.0.68; SetPos, OpenMW 0.51 transformationextensions.cpp OpSetPos): axis K of mover
 * REFERENCE to VALUE (map units) from where its loaded placement stands now, the other axes kept; 1 when done (its
 * placement loaded: its position now is known). The floating crates of Old Mournhold's Forgotten Sewer ride the water
 * this way (script floatAboveStartHeight: SetPos Z to the level). */
int AW_MoverSetAxis(unsigned reference,int k,float value){
    float now[3],d[3]={0,0,0};
    if(k<0 || k>2 || !AW_MoverOrigin(reference,now))return 0;
    d[k]=value-now[k];
    return d[k]==0 || AW_MoverShift(reference,d);
}
int AW_MoverAtStart(unsigned reference){
    int i;hd_mover_t *m;vec3_t back,unturn;
    if((i=mover_find(reference))<0)return 0;
    m=&movers[i];
    VectorScale(m->shift,-1,back);m->shift[0]=m->shift[1]=m->shift[2]=0;
    VectorScale(m->turn,-1,unturn);m->turn[0]=m->turn[1]=m->turn[2]=0;
    if(back[0] || back[1] || back[2] || unturn[0] || unturn[1] || unturn[2])mover_motion++;   /* ROUTE-SWITCH-PRESS-77 */
    if(m->since>=0){   /* a pending one is still at its start */
        if(unturn[0] || unturn[1] || unturn[2])mover_turn(m,unturn,NULL);
        if(back[0] || back[1] || back[2])mover_place(m,back,1);
    }
    m->since=0;
    if(m->adopted)m->oscillates=1;   /* MWSCRIPT-ROTATE-NO-ENTITY-59: its script sets it back now and then */
    return 1;
}
void AW_MoverReset(void){
    int i;
    for(i=0;i<mover_count;i++)AW_MoverAtStart(movers[i].ref);
    for(i=mover_count-1;i>=0;i--)if(movers[i].adopted)mover_drop(i);   /* New Game, a loaded game: none adopted */
}
/* Saved games (WORLD-BUTTONS-62 part 3; OpenMW keeps a moved reference's position and rotation with the game):
 * "AWMV" u8 1 u16 count, count x (u32 reference, f32 shift x y z, f32 turn pitch yaw roll), big-endian: 7 + 28 x
 * count bytes, only the movers away from their start. Import: a row whose reference is not a mover of this image is
 * left out (other game data); the movers stand there when their placements load. -1: no room / unreadable.
 * MWSCRIPT-ROTATE-NO-ENTITY-59: an adopted row is written with the reference's top bit set (AWMV_ADOPTED; a
 * reference of the game data never has it: the merged master's numbers and the cut pieces' bits stay below 2^31), so
 * an older reader leaves it out as other game data, and this one adopts it again: it stands there when the room that
 * draws it loads, or now when the loaded room draws it. */
#define AWMV_ADOPTED 0x80000000UL
static void mv_put32(unsigned char *p,unsigned long v){p[0]=(unsigned char)(v>>24);p[1]=(unsigned char)(v>>16);p[2]=(unsigned char)(v>>8);p[3]=(unsigned char)v;}
static unsigned long mv_get32(const unsigned char *p){return ((unsigned long)p[0]<<24)|((unsigned long)p[1]<<16)|((unsigned long)p[2]<<8)|p[3];}
static void mv_putf(unsigned char *p,float f){union{float f;unsigned int u;}x;x.f=f;mv_put32(p,x.u);}
static float mv_getf(const unsigned char *p){union{float f;unsigned int u;}x;x.u=(unsigned int)mv_get32(p);return x.f;}
int AW_MoverExport(unsigned char *out,int capacity){
    int i,k,n=0,at=7;
    for(i=0;i<mover_count;i++)if(MOVED(&movers[i]))n++;
    if(capacity<7+28*n)return -1;
    memcpy(out,"AWMV",4);out[4]=1;out[5]=(unsigned char)(n>>8);out[6]=(unsigned char)n;
    for(i=0;i<mover_count;i++){
        if(!MOVED(&movers[i]))continue;
        mv_put32(out+at,(unsigned long)movers[i].ref|(movers[i].adopted?AWMV_ADOPTED:0));at+=4;
        for(k=0;k<3;k++){mv_putf(out+at,movers[i].shift[k]);at+=4;}
        for(k=0;k<3;k++){mv_putf(out+at,movers[i].turn[k]);at+=4;}
    }
    return at;
}
int AW_MoverImport(const unsigned char *p,int bytes){
    int i,k,n,at=7,row;
    if(bytes<7 || memcmp(p,"AWMV",4) || p[4]!=1)return -1;
    n=(p[5]<<8)|p[6];
    if(bytes<7+28*n)return -1;
    for(i=0;i<n;i++){
        float v[6];
        for(k=0;k<6;k++){v[k]=mv_getf(p+at+28*i+4+4*k);if(!isfinite(v[k]) || v[k]>1e6f || v[k]<-1e6f)return -1;}
    }
    for(i=0;i<n;i++,at+=28){
        float v[6];unsigned long ref=mv_get32(p+at);unsigned pid=0;
        for(k=0;k<6;k++)v[k]=mv_getf(p+at+4+4*k);
        if(ref&AWMV_ADOPTED){
            /* MWSCRIPT-ROTATE-NO-ENTITY-59: a placement a script moved, adopted again (left out when the rows are full) */
            ref&=~AWMV_ADOPTED;
            if(!ref || ((row=mover_find((unsigned)ref))<0 && (row=mover_insert((unsigned)ref))<0))continue;
            if(movers[row].adopted && !movers[row].loaded && aw_chim_place_adopt &&
               aw_chim_place_adopt((unsigned)ref,NULL,&pid)){movers[row].pid=pid;movers[row].loaded=1;}
        }else if((row=mover_find((unsigned)ref))<0)continue;
        for(k=0;k<3;k++){movers[row].shift[k]=v[k];movers[row].turn[k]=v[3+k];}
        if(movers[row].loaded){movers[row].since=-1;mover_pending=1;}   /* loaded already: placed on the next tick */
    }
    return at;
}
int AW_HingedDoorProtect(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    return v && v->_float>0 && door_row((unsigned)v->_float)>=0;
}
void AW_HingedDoorSpawn(void){
    int i,j,row,k;edict_t *e;eval_t *v;model_t *m;hd_door_t *d;float corner[2];
    load();
    /* a second spawn of the same map: its edicts again, its placements kept */
    for(i=j=0;i<placed_count;i++){
        if(placed[i].edict){if(placed[i].dir)moving--;continue;}
        placed[j++]=placed[i];
    }
    placed_count=j;
    if(!row_count || !sv.active)return;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || !e->v.classname || strcmp(pr_strings+e->v.classname,"func_wall") || e->v.solid!=SOLID_BSP)continue;
        v=GetEdictFieldValue(e,"aw_ref");
        if(!v || v->_float<=0 || (row=door_row((unsigned)v->_float))<0)continue;
        k=(int)e->v.modelindex;m=k>0 && k<MAX_MODELS?sv.models[k]:NULL;
        /* a CHIM frame's collision-only marker (no faces) is not the door */
        if(!m || m->type!=mod_brush || !m->nummodelsurfaces)continue;
        for(k=0;k<2;k++)corner[k]=fabs(m->mins[k])>fabs(m->maxs[k])?fabs(m->mins[k]):fabs(m->maxs[k]);
        d=add((unsigned)v->_float,row,e->v.origin,(float)sqrt(corner[0]*corner[0]+corner[1]*corner[1]),e->v.angles[1]);
        if(!d)break;
        d->edict=i;
    }
    /* A CHIM placement door (a frame's or a CHIM room's) is drawn and collided
     * by its placement. The collision-only marker edict a CHIM map keeps for
     * an activated object (tools/chim/frame_map.py keep_activated: the census
     * hall door) would stand shut in its doorway and hide the placement from
     * the aim, so it stops being solid. */
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free || !e->v.classname || strcmp(pr_strings+e->v.classname,"func_wall") || e->v.solid!=SOLID_BSP)continue;
        v=GetEdictFieldValue(e,"aw_ref");
        k=(int)e->v.modelindex;m=k>0 && k<MAX_MODELS?sv.models[k]:NULL;
        if(!v || v->_float<=0 || !m || m->type!=mod_brush || m->nummodelsurfaces)continue;
        for(j=0;j<placed_count;j++)
            if(!placed[j].edict && placed[j].ref==(unsigned)v->_float){e->v.solid=SOLID_NOT;SV_LinkEdict(e,false);break;}
    }
    /* The saved pose: the world change list's open doors (CELL-CHANGES-59), and the story's (the census hall door:
     * aw_story.hall_open, which an older save carries alone). */
    for(i=0;i<placed_count;i++){
        d=&placed[i];
        if(d->dir || d->amount>0 || !saved_open(d->ref))continue;
        d->amount=AW_HINGE_OPEN_DEGREES;pose(d,d->amount);
    }
}
int AW_HingedDoorPlacement(unsigned pid,unsigned reference,const float *origin,float radius,float *yaw){
    int i,row;hd_door_t *d;
    if(AW_TrackPlacement(pid,reference,origin))return 1;   /* a part of an animated object (aw_trackplay.c) */
    if((row=door_row(reference))<0)return AW_MoverPlacement(pid,reference);   /* WORLD-BUTTONS-62 */
    for(i=0;i<placed_count;i++){
        d=&placed[i];
        if(!d->edict && d->pid==pid){*yaw=d->closed-d->amount;return 1;}
    }
    d=add(reference,row,origin,radius,*yaw);
    if(!d)return 0;
    d->pid=pid;
    /* a door left open (the world change list, or the story's) comes back open in its placement too */
    if(saved_open(reference)){d->amount=AW_HINGE_OPEN_DEGREES;*yaw=d->closed-d->amount;}
    return 1;
}
void AW_HingedDoorRecentre(const float *d){
    int i,k;
    for(i=0;i<placed_count;i++)if(!placed[i].edict)for(k=0;k<2;k++)placed[i].origin[k]-=d[k];
}
/* WANDER-DOOR-RULE-66 (aw_hinged_door.h): the doors a resident may stand in front of; no search */
int AW_HingedDoorCount(void){return sv.active?placed_count:0;}
int AW_HingedDoorShut(int i,float origin[3],unsigned *reference){
    const hd_door_t *d;
    if(i<0 || i>=placed_count)return 0;
    d=&placed[i];
    if(d->dir || d->amount>0 || (d->edict && EDICT_NUM(d->edict)->free))return 0;
    VectorCopy(d->origin,origin);*reference=d->ref;
    return 1;
}
/* aw_hinged_door go [N] (test sessions, CELL-CHANGES-59 slice 2): the player 40 units in front of door N of the list
 * (on the side they stand), the eye 8 units above its origin, aimed at its middle; the side of the hinge the door's
 * leaf lies on is tried both ways (and the other face last); when none of them aims at it, the first spot is kept (for
 * a picture). The spot is not checked for room to stand: noclip after it. 1 when the door is under the crosshair. */
static int go_door(int k){
    hd_door_t *d;edict_t *p;float c,s,side,leaf,eye_z;vec3_t mid,delta,angles,forward,right,up;int tries;
    if(k<0 || k>=placed_count || !sv.active || !svs.clients || !(p=svs.clients[0].edict))return 0;
    /* the door's facing through the engine's own AngleVectors (no libm sin/cos: 68040-unimplemented paths) */
    d=&placed[k];angles[0]=angles[2]=0;angles[1]=d->closed-d->amount;AngleVectors(angles,forward,right,up);
    c=forward[0];s=forward[1];
    side=(p->v.origin[0]-d->origin[0])*c+(p->v.origin[1]-d->origin[1])*s>=0?1.f:-1.f;
    eye_z=d->origin[2]+8;
    for(tries=0;tries<5;tries++){
        leaf=d->radius*.5f*((tries&1)?-1.f:1.f);
        mid[0]=d->origin[0]-s*leaf;mid[1]=d->origin[1]+c*leaf;mid[2]=eye_z;
        p->v.origin[0]=mid[0]+((tries&2)?-side:side)*40*c;p->v.origin[1]=mid[1]+((tries&2)?-side:side)*40*s;
        p->v.origin[2]=eye_z-p->v.view_ofs[2];SV_LinkEdict(p,false);
        VectorSubtract(mid,p->v.origin,delta);delta[2]-=p->v.view_ofs[2];
        cl.viewangles[0]=0;cl.viewangles[1]=(float)(atan2(delta[1],delta[0])*180/M_PI);cl.viewangles[2]=0;
        if(tries<4 && aimed()==d)return 1;      /* the fifth: back to the first spot, not aimed */
    }
    return 0;
}
/* the door of a test command: the door number N given as the argument at ARG, else the one under the crosshair */
static hd_door_t *chosen(int arg){
    int k=-1;
    if(Cmd_Argc()>arg && Q_sscanf(Cmd_Argv(arg),"%d",&k)==1)return k>=0 && k<placed_count?&placed[k]:NULL;
    return aimed();
}
/* dbg door: open or close the door under the crosshair, locks ignored;
 * "status" counts, "list" each door of the map. */
static void command(void){
    char *a=Cmd_Argc()>1?Cmd_Argv(1):"";int i,list=!Q_strcasecmp(a,"list");hd_door_t *d;
    load();
    /* dbg doorlocks [on/off]: every door's lock (load and hinged) on or off; no argument prints it */
    if(!Q_strcasecmp(a,"locks")){
        char *w=Cmd_Argc()>2?Cmd_Argv(2):"";
        if(Cmd_Argc()>3 || (*w && Q_strcasecmp(w,"on") && Q_strcasecmp(w,"off") && strcmp(w,"1") && strcmp(w,"0") &&
           Q_strcasecmp(w,"true") && Q_strcasecmp(w,"false"))){
            Con_Printf("Usage: dbg doorlocks [on/off, true/false or 1/0]\n");return;
        }
        if(*w)door_locks=!Q_strcasecmp(w,"on") || !strcmp(w,"1") || !Q_strcasecmp(w,"true");
        else door_locks=!door_locks;   /* DBG-SUPERSPEED-62: bare turns it the other way */
        if(!door_locks)AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark: every lock ignored */
        Con_Printf("Door locks %s (%ld locked load doors and keyed doors in the table; god mode or the key opens them).\n",
                   door_locks?"on":"off: every lock ignored",(long)lock_count);
        return;
    }
    /* CELL-CHANGES-59 slice 2, test sessions (N: the door's number in "list"; without it the door under the crosshair):
     *   go [N]                 the player in front of it (go_door); N past the doors here: a door's reference
     *   use [N]                the player's use of it (its lock holds, as E: a script's Activate, OpenMW's rule)
     *   lock [N [level]]       the console's Lock (no level: the level it had last), kept like a script's
     *   unlock [N]             the console's Unlock, kept the same way */
    /* LOCKPICK-OPEN-67: dbg door security (the aimed lock, the tool in hand, the counts) and dbg door pick (the attack
     * with the tool in hand on the aimed lock, as its hit key would do it), aw_security.c */
    if(!Q_strcasecmp(a,"security") || !Q_strcasecmp(a,"pick")){AW_SecurityCommand(1);return;}
    if(!Q_strcasecmp(a,"use")){
        if(!(d=chosen(2))){Con_Printf("No such hinged door here (%ld doors).\n",(long)placed_count);return;}
        use_door(d,0);
        Con_Printf("Door %lu %s.\n",(unsigned long)d->ref,d->dir>0?"opening":d->dir<0?"closing":"stays as it is (locked)");
        return;
    }
    if(!Q_strcasecmp(a,"go")){
        int k=0;
        if(Cmd_Argc()>2 && Q_sscanf(Cmd_Argv(2),"%d",&k)!=1)k=-1;
        /* DOOR-TRAPS-NOT-SPRUNG-55: a number past this place's doors is a door's reference (a test session's known
         * trapped door, whatever its place in the list) */
        if(k>=placed_count){int j;for(j=0;j<placed_count && placed[j].ref!=(unsigned)k;j++){}k=j<placed_count?j:-1;}
        if(k<0 || k>=placed_count){Con_Printf("aw_hinged_door go: %ld doors here.\n",(long)placed_count);return;}
        AW_DebugUse(AW_DEBUG_USE_TELEPORT);   /* SAVE-ANCESTRY-75: the debug-use mark */
        Con_Printf("aw_hinged_door go: door %lu %s.\n",(unsigned long)placed[k].ref,
                   go_door(k)?"under the crosshair":"not under the crosshair from its front");
        return;
    }
    if(!Q_strcasecmp(a,"lock") || !Q_strcasecmp(a,"unlock")){
        int lock=!Q_strcasecmp(a,"lock"),level=-1;
        if(Cmd_Argc()>3 && Q_sscanf(Cmd_Argv(3),"%d",&level)!=1)level=-1;
        d=chosen(2);
        if(!d){Con_Printf("No such hinged door here (%ld doors).\n",(long)placed_count);return;}
        if(!aw_object_lock || !aw_object_lock(d->ref,lock,level<0?-1:level>100?100:level)){
            Con_Printf("Locks are not kept in this build.\n");return;}
        AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark */
        Con_Printf("Door %lu %s%s.\n",(unsigned long)d->ref,locked(d)?"locked":"unlocked",
                   lock && !door_locks?" (dbg doorlocks off: every lock ignored)":"");
        return;
    }
    if(list || !Q_strcasecmp(a,"status")){
        int edicts=0;
        for(i=0;i<placed_count;i++)edicts+=placed[i].edict!=0;
        Con_Printf("Hinged doors: %ld in the table, %ld here (%ld room map edicts, %ld CHIM placements), %ld moving%s\n",
            (long)row_count,(long)placed_count,(long)edicts,(long)(placed_count-edicts),(long)moving,
            overflow?", some left out (over 256)":"");
        for(i=0;list && i<placed_count;i++){
            d=&placed[i];
            Con_Printf("  %lu %s %ld/90 deg%s lock %ld%s%s%s at %ld %ld %ld\n",(unsigned long)d->ref,d->edict?"edict":"CHIM",
                (long)d->amount,d->dir>0?" opening":d->dir<0?" closing":"",
                /* the level now: a script's or the console's (the world change list), else the game data's */
                (long)(aw_object_lock_level?aw_object_lock_level(d->ref,original_lock(d->row)):original_lock(d->row)),
                locked(d)?" locked":"",story(d->ref,AW_HINGE_STORY_LOCK)>=0?" (story)":"",
                rows[d->row].flags&AW_HINGE_TRAP?" trap":"",
                (long)d->origin[0],(long)d->origin[1],(long)d->origin[2]);
        }
        return;
    }
    if(!use(1))Con_Printf("No hinged door under the crosshair (within %ld units).\n",(long)HD_REACH);
}
extern int (*aw_hinged_use)(void);
extern int (*aw_hinged_hint)(const char **name,const char **action);
extern float (*aw_hinged_aim)(void);
extern void (*aw_hinged_spawn)(void);
extern void (*aw_hinged_tick)(double seconds);
extern void (*aw_hinged_map_begin)(void);
extern int (*aw_hinged_protect)(edict_t *e);
extern int (*aw_hinged_locked_sound)(void);
extern int (*aw_load_door_lock)(unsigned reference,int use);
/* The original LockedDoor sound to the player, not at a door (aw_scene.c: a
 * room door this start cannot open, CHIM-ROOM-16MB-REFUSAL-48). 1 when played. */
int AW_HingedDoorLockedSound(void){
    sfx_t *s;
    load();
    if(locked_sound<0 || !Cvar_VariableValue("aw_door_sounds"))return 0;
    s=S_PrecacheSound(sounds[locked_sound].path);if(!s)return 0;
    S_StartSound(MAX_EDICTS+HD_PLACED,HD_CHANNEL,s,vec3_origin,sounds[locked_sound].volume,0);
    return 1;
}
void AW_HingedDoorInit(void){
    Cmd_AddCommand("aw_hinged_door",command);
    AW_TrackInit();                       /* the animated objects of the CHIM rooms (ENDGAME-CHAMBER-COLLAPSE-63) */
    aw_hinged_use=AW_HingedDoorUse;aw_hinged_hint=AW_HingedDoorHint;aw_hinged_spawn=AW_HingedDoorSpawn;
    aw_hinged_aim=AW_HingedDoorAimDistance;   /* HUD-TEXTS-OVERLAP-67: the one focus a frame */
    aw_hinged_tick=AW_HingedDoorTick;aw_hinged_map_begin=AW_HingedDoorMapBegin;aw_hinged_protect=AW_HingedDoorProtect;
    aw_hinged_locked_sound=AW_HingedDoorLockedSound;
    aw_load_door_lock=AW_HingedDoorLoadLock;
    aw_trap_spring=AW_TrapSpring;   /* the containers' traps (aw_inventory.c container_open) */
    /* TELEKINESIS-EFFECT-73: a container's trap sprung at range; the reach the effect adds (aw_scene.c) */
    {extern int (*aw_trap_spring_far)(unsigned reference);aw_trap_spring_far=trap_spring_far;}
    {extern void (*aw_hinged_reach)(float extra);aw_hinged_reach=reach_extra;}
    {extern const char *(*aw_trap_armed)(unsigned reference);aw_trap_armed=AW_TrapSpell;}   /* and the box's Trapped line */
    /* DOOR-TRAPS-NOT-SPRUNG-55: a door's own box, its lock and its trap (aw_scene.c) */
    {extern int (*aw_door_focus)(unsigned reference,int *level);aw_door_focus=AW_DoorFocus;}
    aw_lock_pass=container_lock_pass;   /* and their locks (LOCKED-CONTAINERS-NEVER-OPEN-67) */
    AW_SecurityInit();   /* lockpicks and the Open spell on the same locks (LOCKPICK-OPEN-67, aw_security.c) */
}
