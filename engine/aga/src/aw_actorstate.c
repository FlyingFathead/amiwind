/* SPDX-License-Identifier: GPL-2.0-or-later
 * The actor record (aw_actorstate.h, docs/ACTOR_STATE.md): the actor table's rows read from disk when needed, the
 * live records of the actors play has touched in a fixed pool, the dead counts. The rules of the calls are
 * OpenMW's script extensions' (apps/openmw/mwscript/statsextensions.cpp, aiextensions.cpp,
 * containerextensions.cpp; apps/openmw/mwmechanics/stat.cpp), written independently. */
#include <stdlib.h>
#include <string.h>
#include "aw_actorstate.h"
#include "aw_stats.h"
#include "aw_tryalloc.h"

#define ACTB_BYTES 98        /* v0.0.76 (ACTOR-HELLO-CLAMPED-61): + u16 Hello at 96; a table before it has 96-byte rows */
#define ACTB_OLD_BYTES 96    /* (Hello there only as the byte at 49, cut at 255; the byte stays in the newer rows) */
#define AINV_BYTES 6
#define AITM_BYTES 32        /* v0.0.61: + u16 enchantment; a table before it has 28-byte rows (AITM_SIZE) */
#define AITM_OLD_BYTES 28
#define ASPT_BYTES 4
#define AENC_BYTES 16
#define APCS_HEAD 16
#define GOLD_ITEM 0          /* AITM row 0 is the gold item (tools/mwscript/actors.py) */

typedef struct {uint32_t offset,rows,bytes;} section_t;
/* ACTOR-BASE-SPELL-ASK-READS-DISK-76: a short base spell list kept (base_rows); KEY is its ACTB row + 1, 0 none */
#define BASE_MEMO 32
typedef struct {uint16_t key,count,row[BASE_MEMO];} base_memo_t;
typedef struct {
    aw_actorstate_io_t io;
    section_t actb,ainv,aitm,aspt,aspl,aspc,aspe,aeff,amge,strs,aenc,apcs;
    float rule[3];             /* fUnarmoredBase1, fUnarmoredBase2, iBaseArmorSkill (AITM row 0; AW_ActorItemArmor) */
    unsigned char sheet_bit;   /* the AINV flag of the fight sheet's pieces: AWI_INV_SHEET, AWI_INV_EQUIPPED before it */
    aw_actor_t *block[AW_ACTOR_POOL_MAX/AW_ACTOR_POOL];   /* the live records, blocks never move */
    int blocks;
    aw_actor_t player;
    uint16_t *dead;            /* per ACTB row */
    uint16_t *bound_spells;    /* per ASPT row, AW_ActorBoundEffects (NULL until its first ask) */
    uint32_t file_bytes;       /* the table file's own length (its header; SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76) */
    int nactors,cursor,player_row,last;
    aw_actorstate_stats_t stats;
    base_memo_t memo[2];       /* the player's base spell list and the last other one asked (base_rows) */
} state_t;
static state_t *st;
#define AW_ACTOR_RECORD_BYTES 200     /* one live record (200 on the Amiga since v0.0.76, Hello in 16 bits; 198 before) */
#define AW_ACTOR_POOL_GROWN 8064      /* AW_ACTOR_POOL_MAX less the first block */
#define AW_ACTOR_CHANGE_BYTES 4       /* one item or spell change */
#define AW_ACTOR_CHANGES_ALL 16384    /* item and spell changes of all actors together at most */
typedef char aw_actor_record_fits[(sizeof(aw_actor_t)<=AW_ACTOR_RECORD_BYTES || sizeof(void *)>4)?1:-1];
typedef char aw_actor_grown_ok[(AW_ACTOR_POOL_GROWN==AW_ACTOR_POOL_MAX-AW_ACTOR_POOL)?1:-1];
AW_RESIDENT_GROWS("actor records past the first block (ACTOR-STATE-POOL-LIMITS-54)",AW_ACTOR_POOL_GROWN,AW_ACTOR_RECORD_BYTES);
AW_RESIDENT_GROWS("actor item and spell changes (ACTOR-STATE-POOL-LIMITS-54)",AW_ACTOR_CHANGES_ALL,AW_ACTOR_CHANGE_BYTES);
static int change_entries;           /* item and spell change capacity of all records together */
#define RECORDS() (st->blocks*AW_ACTOR_POOL)
#define KEPT_RECORD(a) (((a)->flags&(AWL_USED|AWL_CHANGED))==(AWL_USED|AWL_CHANGED))
#define REC(i) (&st->block[(i)/AW_ACTOR_POOL][(i)%AW_ACTOR_POOL])
/* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): the worn records, beside the live records (a record's own bytes are all
 * taken on the Amiga), one per record that wears another set than its start set (AWL_WORN), found by the record's
 * address (the records never move). Their memory counts against the item and spell changes' (AW_ACTOR_CHANGES_ALL):
 * nothing until the first, freed with the last. The rest is below with the inventory. */
#define SLOTS AW_ACTOR_SLOTS
typedef struct {const aw_actor_t *owner;uint16_t slot[SLOTS];} worn_t;
#define WORN_CHANGES ((int)((sizeof(worn_t)+AW_ACTOR_CHANGE_BYTES-1)/AW_ACTOR_CHANGE_BYTES))
static worn_t *worn_list;static int worn_used,worn_room;
static void worn_drop(aw_actor_t *a);
static unsigned long worn_bytes(void){return (unsigned long)worn_room*sizeof(worn_t);}
static void release(aw_actor_t *a){
    worn_drop(a);
    change_entries-=a->items_capacity+a->spells_capacity;
    if(a->items)free(a->items);
    if(a->spells)free(a->spells);
    a->items=NULL;a->spells=NULL;a->nitems=a->nspells=a->items_capacity=a->spells_capacity=0;
}
/* UNDERWATER-BREATH-62 (v0.0.63 release check): counts every emptying of the pool (a loaded game, a New Game, the
 * table opened again): the player's record then starts again from its base, so what was added to it (the race's
 * abilities) has to be added again (aw_mwhost.c creation_spells) */
static unsigned long pool_epoch;
unsigned long AW_ActorStateEpoch(void){return pool_epoch;}
/* ACTOR-HEALTH-STATES-74: one more each time the pool makes a record, loads records or is emptied (declared where it
 * is read, aw_actorhealth.c: an entity found without a record keeps that answer until this moves) */
static unsigned long pool_generation;
unsigned long AW_ActorStateGeneration(void);   /* its prototype here: the engine build refuses a function without one */
unsigned long AW_ActorStateGeneration(void){return pool_generation;}
static void pool_empty(void){
    int i;
    pool_epoch++;pool_generation++;
    for(i=0;i<RECORDS();i++)release(REC(i));
    for(i=0;i<st->blocks;i++)memset(st->block[i],0,sizeof(aw_actor_t)*AW_ACTOR_POOL);
    release(&st->player);memset(&st->player,0,sizeof(st->player));
    st->cursor=st->last=0;
}
/* one more block (0: at AW_ACTOR_POOL_MAX or no memory) */
static int grow(void){
    aw_actor_t *b;
    if(st->blocks>=AW_ACTOR_POOL_MAX/AW_ACTOR_POOL)return 0;
    if(!(b=(aw_actor_t *)AW_TryMalloc(sizeof(aw_actor_t)*AW_ACTOR_POOL)))return 0;
    memset(b,0,sizeof(aw_actor_t)*AW_ACTOR_POOL);
    st->block[st->blocks++]=b;
    return 1;
}

#define U16(p) ((unsigned)(((p)[0]<<8)|(p)[1]))
static uint32_t u32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static float f32(const unsigned char *p){uint32_t u=u32(p);float f;memcpy(&f,&u,4);return f;}
static int fetch(uint32_t offset,void *out,uint32_t bytes){
    st->stats.reads++;
    return st->io.read && !st->io.read(st->io.context,offset,out,bytes);
}
static int find_section(const unsigned char *head,uint32_t head_bytes,const char *tag,section_t *out){
    unsigned n,i;
    memset(out,0,sizeof(*out));
    if(head_bytes<16)return 0;
    n=U16(head+6);
    for(i=0;i<n && 16+16*i+16<=head_bytes;i++){
        const unsigned char *d=head+16+16*i;
        if(!memcmp(d,tag,4)){out->offset=u32(d+4);out->rows=u32(d+8);out->bytes=u32(d+12);return 1;}
    }
    return 0;
}
static char fold(char c){return c>='A' && c<='Z'?(char)(c+32):c;}
/* String INDEX of STRS into OUT (CAPACITY bytes), folded when FOLDED (the ids; a name to show keeps its case). */
static int string_at(int index,char *out,int capacity,int folded){
    unsigned char b[4];int n;
    out[0]=0;
    if(index<0 || (uint32_t)index>=st->strs.rows || !fetch(st->strs.offset+4u*(uint32_t)index,b,4))return 0;
    if(!fetch(st->strs.offset+4u*st->strs.rows+u32(b),out,(uint32_t)capacity-1)){
        /* near the end of the file: read what is there, a byte at a time */
        for(n=0;n<capacity-1;n++)if(!fetch(st->strs.offset+4u*st->strs.rows+u32(b)+(uint32_t)n,out+n,1))break;
        out[n]=0;
    }
    out[capacity-1]=0;
    if(folded)for(n=0;out[n];n++)out[n]=fold(out[n]);
    return 1;
}
static int string_of(int index,char *out,int capacity){return string_at(index,out,capacity,1);
}

static void remap_free(void);
void AW_ActorStateClose(void){
    int i;
    remap_free();   /* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76: a load's remap names this table's rows */
    if(!st)return;
    pool_empty();
    if(worn_list){free(worn_list);worn_list=NULL;change_entries-=worn_room*WORN_CHANGES;worn_used=worn_room=0;}
    for(i=0;i<st->blocks;i++)free(st->block[i]);
    AW_ActorFindForget();
    if(st->dead)free(st->dead);
    if(st->bound_spells)free(st->bound_spells);
    free(st);st=NULL;
}
int AW_ActorStateReady(void){return st!=NULL;}
int AW_ActorCount(void){return st?st->nactors:0;}
int AW_ActorStateOpen(const unsigned char *head,uint32_t head_bytes,const aw_actorstate_io_t *io){
    section_t actb;
    AW_ActorStateClose();
    if(!head || !io || !io->read || !find_section(head,head_bytes,"ACTB",&actb) || !actb.rows ||
       (actb.bytes!=actb.rows*ACTB_BYTES && actb.bytes!=actb.rows*ACTB_OLD_BYTES))return 0;
    if(!(st=(state_t *)AW_TryMalloc(sizeof(state_t))))return 0;
    memset(st,0,sizeof(*st));
    st->io=*io;st->actb=actb;
    st->file_bytes=head_bytes>=12?u32(head+8):0;   /* "AWMS" u16 version u16 sections u32 file bytes (tools/mwscript/awms.py) */
    find_section(head,head_bytes,"AINV",&st->ainv);find_section(head,head_bytes,"AITM",&st->aitm);
    find_section(head,head_bytes,"ASPT",&st->aspt);find_section(head,head_bytes,"ASPL",&st->aspl);
    find_section(head,head_bytes,"ASPC",&st->aspc);
    find_section(head,head_bytes,"ASPE",&st->aspe);find_section(head,head_bytes,"AEFF",&st->aeff);
    find_section(head,head_bytes,"AMGE",&st->amge);    /* absent before v0.0.58: no effects to make or enchant with */     /* absent in a table before v0.0.58: no spells for sale */
    find_section(head,head_bytes,"STRS",&st->strs);
    /* v0.0.61 (PLAYER-CASTING-59): the enchantments and the starting spells; absent in older tables */
    if(find_section(head,head_bytes,"AENC",&st->aenc) && st->aenc.bytes!=st->aenc.rows*AENC_BYTES)memset(&st->aenc,0,sizeof(st->aenc));
    if(find_section(head,head_bytes,"APCS",&st->apcs) && st->apcs.bytes!=APCS_HEAD+2*st->apcs.rows)memset(&st->apcs,0,sizeof(st->apcs));
    /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): the armour rule's settings on the gold row (tools/mwscript/actors.py
     * ACTOR_BEAST); a table before them has none there: Morrowind's */
    st->rule[0]=0.1f;st->rule[1]=0.065f;st->rule[2]=30.0f;
    st->sheet_bit=AWI_INV_EQUIPPED;
    {aw_item_t gold;
     if(AW_ActorItem(GOLD_ITEM,&gold) && gold.rating>0){st->rule[0]=gold.speed;st->rule[1]=gold.reach;st->rule[2]=(float)gold.rating;}
     /* the table marks the sheet's pieces apart (tools/mwscript/actors.py GOLD_SHEET_APART) */
     if(AW_ActorItem(GOLD_ITEM,&gold) && (gold.flags&0x40))st->sheet_bit=AWI_INV_SHEET;}
    st->nactors=(int)actb.rows;pool_generation++;
    if(!(st->dead=(uint16_t *)AW_TryMalloc(sizeof(uint16_t)*(unsigned long)st->nactors)) || !grow()){
        AW_ActorStateClose();return 0;}
    memset(st->dead,0,sizeof(uint16_t)*(unsigned long)st->nactors);
    st->player_row=AW_ActorFind("player");
    return 1;
}
const aw_actorstate_stats_t *AW_ActorStateStats(void){static aw_actorstate_stats_t none;return st?&st->stats:&none;}
unsigned long AW_ActorStateResident(void){
    unsigned long n;int i;
    if(!st)return 0;
    n=(unsigned long)sizeof(state_t)+sizeof(uint16_t)*(unsigned long)st->nactors+
      (unsigned long)RECORDS()*sizeof(aw_actor_t);
    for(i=0;i<RECORDS();i++)n+=4UL*(REC(i)->items_capacity+REC(i)->spells_capacity);
    return n+worn_bytes();
}
int AW_ActorStateLive(int *changed){
    int i,n=0,c=0;
    if(st)for(i=0;i<RECORDS();i++){
        if(REC(i)->flags&AWL_USED)n++;
        if((REC(i)->flags&(AWL_USED|AWL_CHANGED))==(AWL_USED|AWL_CHANGED))c++;
    }
    if(changed)*changed=c;
    return n;
}

/* --- the table on disk --- */
/* the ACTB row size: 98 bytes since v0.0.76, 96 in a table before it */
static uint32_t actb_size(void){return st->actb.bytes==st->actb.rows*ACTB_OLD_BYTES?ACTB_OLD_BYTES:ACTB_BYTES;}
int AW_ActorBase(int row,aw_actor_base_t *o){
    unsigned char r[ACTB_BYTES];int i;uint32_t size;
    if(!st || row<0 || row>=st->nactors)return 0;
    size=actb_size();
    if(!fetch(st->actb.offset+(uint32_t)row*size,r,size))return 0;
    o->id=(uint16_t)U16(r);o->kind=r[2];o->flags=r[3];o->level=(short)U16(r+4);
    for(i=0;i<8;i++)o->attributes[i]=(unsigned short)U16(r+6+2*i);
    memcpy(o->skills,r+22,27);
    /* ACTOR-HELLO-CLAMPED-61: Hello whole from the row's u16 at 96; an older row has only its byte (cut at 255) */
    o->hello=(unsigned short)(size>=ACTB_BYTES?U16(r+96):r[49]);
    o->fight=r[50];o->flee=r[51];o->alarm=r[52];o->disposition=r[53];o->reputation=r[54];
    o->rank=(short)(signed char)r[55];
    o->health=(unsigned short)U16(r+56);o->magicka=(unsigned short)U16(r+58);o->fatigue=(unsigned short)U16(r+60);
    o->race=(uint16_t)U16(r+62);o->clas=(uint16_t)U16(r+64);o->faction=(uint16_t)U16(r+66);o->gold=u32(r+68);
    o->inv_first=(uint16_t)U16(r+72);o->inv_count=(uint16_t)U16(r+74);
    o->spell_first=(uint16_t)U16(r+76);o->spell_count=(uint16_t)U16(r+78);
    /* bit 7: the creature holds items (tools/mwscript/actors.py CREATURE_HOLDS); bit 6 of a person's: a beast race
     * (ACTOR_BEAST, v0.0.74) */
    o->weapon=r[80];o->type=r[81]&31;o->beast=(unsigned char)(o->kind==0 && (r[81]&64));
    o->sheet_apart=(unsigned char)(o->kind==0 && (r[81]&32));
    for(i=0;i<6;i++)o->attack[i]=(unsigned short)U16(r+82+2*i);
    o->soul=(unsigned short)U16(r+94);
    o->holds=(unsigned char)(o->kind==0 || (r[81]&128));
    return 1;
}
/* the AITM row size: 32 bytes since v0.0.61, 28 in a table before it */
static uint32_t aitm_size(void){return st->aitm.rows && st->aitm.bytes==st->aitm.rows*AITM_OLD_BYTES?AITM_OLD_BYTES:AITM_BYTES;}
int AW_ActorItem(int item,aw_item_t *o){
    unsigned char r[AITM_BYTES];uint32_t size;
    if(!st || item<0 || (uint32_t)item>=st->aitm.rows)return 0;
    size=aitm_size();
    if(!fetch(st->aitm.offset+(uint32_t)item*size,r,size))return 0;
    o->id=(uint16_t)U16(r);o->kind=r[2];o->type=r[3];o->health=(unsigned short)U16(r+4);o->rating=(unsigned short)U16(r+6);
    memcpy(o->damage,r+8,6);o->flags=(unsigned short)U16(r+14);o->weight=f32(r+16);o->speed=f32(r+20);o->reach=f32(r+24);
    o->enchant=(uint16_t)(size>=AITM_BYTES?U16(r+28):AW_ACTOR_NONE);
    return 1;
}
/* ARRIVAL-LONG-FRAME-DEV6-59: the ids found lately and their rows (a binary search on disk is about 12 probes of
 * three small reads each; the arrival's residents asked theirs again and again): FIND_MEMO answers, round robin,
 * cleared with the table (st) */
#define FIND_MEMO 64
static struct {char id[40];int row;const void *table;} find_memo[FIND_MEMO];static int find_memo_next;
static void ench_forget(void);
void AW_ActorFindForget(void){memset(find_memo,0,sizeof(find_memo));find_memo_next=0;ench_forget();}
int AW_ActorFind(const char *id){
    char want[64],have[64];int low=0,high,i;
    if(!st || !id)return AW_ACTOR_NONE;
    for(i=0;i<63 && id[i];i++)want[i]=fold(id[i]);
    want[i]=0;
    st->stats.finds++;
    for(i=0;i<FIND_MEMO;i++)if(find_memo[i].table==(const void *)st && !strcmp(find_memo[i].id,want))return find_memo[i].row;
    high=st->nactors-1;
    while(low<=high){
        int mid=(low+high)/2,cmp;unsigned char b[2];
        if(!fetch(st->actb.offset+(uint32_t)mid*actb_size(),b,2) || !string_of((int)U16(b),have,sizeof(have)))return AW_ACTOR_NONE;
        /* the builder sorts by the folded id's bytes (cp1252): an unsigned compare */
        {const unsigned char *x=(const unsigned char *)have,*y=(const unsigned char *)want;
         while(*x && *x==*y){x++;y++;}cmp=*x<*y?-1:*x>*y;}
        if(!cmp){low=mid;break;}
        if(cmp<0)low=mid+1;else high=mid-1;
    }
    i=low<=high?low:AW_ACTOR_NONE;
    if(strlen(want)<sizeof(find_memo[0].id)){   /* found or not, the answer is kept */
        int k=find_memo_next;find_memo_next=(find_memo_next+1)%FIND_MEMO;
        strcpy(find_memo[k].id,want);find_memo[k].row=i;find_memo[k].table=(const void *)st;
    }
    return i;
}
int AW_ActorOfObject(int object,const uint16_t *oact,int count){
    return oact && object>=0 && object<count?(int)oact[object]:AW_ACTOR_NONE;
}

/* --- live records --- */
/* ACTOR-STATS-ALL-61: a record from its area's stat block (aw_stats.h): the record type's own values, the
 * auto-calculated NPC's derived ones, a creature's skills by specialization; no read of the actor table */
int (*aw_actor_stats_source)(uint32_t reference,struct aw_stat_block_s *out);
static const aw_stat_block_t *pending_block;
static int stats_on=1;
static unsigned long made_from_area,made_from_table;
int AW_ActorStatsSwitch(int on){int was=stats_on;if(on>=0)stats_on=on?1:0;return was;}
void AW_ActorStatsCounts(unsigned long out[2]){out[0]=made_from_area;out[1]=made_from_table;}
static void from_block(aw_actor_t *a,const aw_stat_block_t *s){
    int i,f=s->flags;
    a->level=s->level;
    if(s->kind==AWS_KIND_CREATURE){
        /* CREA FLAG: bipedal 1, respawn 2, swims 16, flies 32, walks 64, essential 128 (OpenMW esm3 loadcrea.hpp) */
        a->kind=1;
        a->record_flags=(unsigned char)(((f&128)?AWR_ESSENTIAL:0)|((f&2)?AWR_RESPAWN:0)|((f&64)?AWR_WALKS:0)|
                                        ((f&16)?AWR_SWIMS:0)|((f&32)?AWR_FLIES:0)|((f&1)?AWR_BIPEDAL:0));
    }else{
        /* NPC_ FLAG: female 1, essential 2, respawn 4 (loadnpc.hpp) */
        a->kind=0;
        a->record_flags=(unsigned char)(((f&1)?AWR_FEMALE:0)|((f&2)?AWR_ESSENTIAL:0)|((f&4)?AWR_RESPAWN:0)|
                                        (s->kind==AWS_KIND_AUTO?AWR_AUTOCALC:0));
    }
    for(i=0;i<8;i++)a->attr_base[i]=s->attributes[i];
    for(i=0;i<27;i++)a->skill_base[i]=s->skills[i];
    for(i=0;i<3;i++)a->dyn_base[i]=a->dyn_cur[i]=s->dynamic[i];
    /* ACTOR-HELLO-CLAMPED-61 (v0.0.76): Hello whole, as the stat block holds it (16 bits, the record's AIDT) */
    a->hello=s->hello;a->fight=s->fight;a->flee=s->flee;a->alarm=s->alarm;
    a->disposition=s->disposition;
}
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (aw_actorstate.h): the host's look at every record made from its base */
void (*aw_actor_made)(aw_actor_t *a,const uint16_t *spells,int n);
static void from_base(aw_actor_t *a,uint32_t reference,int row){
    aw_actor_base_t b;int i;aw_stat_block_t got;
    pool_generation++;
    release(a);memset(a,0,sizeof(*a));
    a->reference=reference;a->base=(uint16_t)row;a->flags=AWL_USED;
    if(stats_on && reference!=AW_ACTOR_PLAYER_REF){
        const aw_stat_block_t *s=pending_block;
        if(!s && aw_actor_stats_source && aw_actor_stats_source(reference,&got))s=&got;
        if(s && s->valid){
            from_block(a,s);made_from_area++;
            if(aw_actor_made)aw_actor_made(a,s->spells,s->nspells<0?0:s->nspells>AWS_SPELLS?AWS_SPELLS:s->nspells);
            return;
        }
    }
    made_from_table++;
    if(!AW_ActorBase(row,&b))return;
    a->level=b.level;a->kind=b.kind;a->record_flags=b.flags;
    for(i=0;i<8;i++)a->attr_base[i]=(short)(b.attributes[i]>32767?32767:b.attributes[i]);
    for(i=0;i<27;i++)a->skill_base[i]=b.skills[i];
    a->dyn_base[0]=a->dyn_cur[0]=b.health;a->dyn_base[1]=a->dyn_cur[1]=b.magicka;a->dyn_base[2]=a->dyn_cur[2]=b.fatigue;
    a->hello=b.hello;a->fight=b.fight;a->flee=b.flee;a->alarm=b.alarm;a->disposition=b.disposition;
    if(aw_actor_made && reference!=AW_ACTOR_PLAYER_REF)aw_actor_made(a,NULL,-1);
}
aw_actor_t *AW_ActorPlayer(void){
    if(!st)return NULL;
    if(!(st->player.flags&AWL_USED)){
        if(st->player_row!=AW_ACTOR_NONE)from_base(&st->player,AW_ACTOR_PLAYER_REF,st->player_row);
        else{release(&st->player);memset(&st->player,0,sizeof(st->player));st->player.base=AW_ACTOR_NONE;}
        st->player.reference=AW_ACTOR_PLAYER_REF;st->player.flags|=AWL_USED;
    }
    return &st->player;
}
aw_actor_t *AW_ActorGet(uint32_t reference,int row,int create){
    int i,free_slot=-1;
    if(!st)return NULL;
    if(reference==AW_ACTOR_PLAYER_REF)return AW_ActorPlayer();
    if(st->last<RECORDS()){   /* the scripts ask for the same actor many times in a row */
        aw_actor_t *a=REC(st->last);
        if((a->flags&AWL_USED) && a->reference==reference && (row==AW_ACTOR_NONE || a->base==row))return a;
    }
    for(i=0;i<RECORDS();i++){
        aw_actor_t *a=REC(i);
        if(!(a->flags&AWL_USED)){if(free_slot<0)free_slot=i;continue;}
        if(a->reference==reference && (row==AW_ACTOR_NONE || a->base==row)){st->last=i;return a;}
    }
    if(!create || row<0 || row>=st->nactors)return NULL;
    if(free_slot<0){
        /* full: drop an unchanged record (it comes back from its base when needed again); when every record is
         * changed, a new block (ACTOR-STATE-POOL-LIMITS-54: a changed record is never lost) */
        for(i=0;i<RECORDS();i++){
            int k=(st->cursor+i)%RECORDS();
            if(!(REC(k)->flags&AWL_CHANGED)){free_slot=k;st->stats.evicted++;break;}
        }
        if(free_slot<0){
            if(!grow()){st->stats.full++;return NULL;}
            free_slot=RECORDS()-AW_ACTOR_POOL;
        }
        st->cursor=(free_slot+1)%RECORDS();
    }
    from_base(REC(free_slot),reference,row);
    st->stats.created++;st->last=free_slot;
    return REC(free_slot);
}
aw_actor_t *AW_ActorFromStats(uint32_t reference,int row,const aw_stat_block_t *b){
    aw_actor_t *a;
    if(!st || !b || !b->valid || reference==AW_ACTOR_PLAYER_REF)return NULL;
    if((a=AW_ActorGet(reference,row,0))!=NULL)return a;     /* kept as it is: play's changes stay */
    pending_block=stats_on?b:NULL;
    a=AW_ActorGet(reference,row,1);
    pending_block=NULL;
    return a;
}
/* a free record for an import (a new block when needed); NULL at AW_ACTOR_POOL_MAX */
static aw_actor_t *import_slot(uint32_t reference){
    int i;
    for(i=0;i<RECORDS();i++)if((REC(i)->flags&AWL_USED) && REC(i)->reference==reference){release(REC(i));return REC(i);}
    for(i=0;i<RECORDS();i++)if(!(REC(i)->flags&AWL_USED))return REC(i);
    return grow()?REC(RECORDS()-AW_ACTOR_POOL):NULL;
}
/* CELL-CHANGES-59 slice 7: the live record of REFERENCE goes (a respawned actor starts from its base again); 1 when
 * there was one. Dead counts stay (OpenMW 0.51 keeps GetDeadCount over respawns). */
int AW_ActorForget(uint32_t reference){
    int i,n=0;
    if(!st || reference==AW_ACTOR_PLAYER_REF)return 0;
    for(i=0;i<RECORDS();i++){
        aw_actor_t *a=REC(i);
        if((a->flags&AWL_USED) && a->reference==reference){release(a);memset(a,0,sizeof(*a));n=1;}
    }
    st->last=0;
    return n;
}
/* A save of another build's actor table is loaded without the ids of its rows (one written before v0.0.76, or one whose
 * ids were left out: SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76): every changed record and every dead count goes (their
 * rows name that table's bases, items and spells); the counts gone. A save with its ids goes through the remap. */
int AW_ActorStateDropAll(void){
    int i,n=0;
    if(!st)return 0;
    for(i=0;i<RECORDS();i++)if(KEPT_RECORD(REC(i)))n++;
    for(i=0;i<st->nactors;i++)if(st->dead[i])n++;
    pool_empty();
    memset(st->dead,0,sizeof(uint16_t)*(unsigned long)st->nactors);
    return n;
}
static void changed(aw_actor_t *a){
    if(!(a->flags&AWL_CHANGED))st->stats.changed++;
    a->flags|=AWL_CHANGED;
}
void AW_ActorMarkChanged(aw_actor_t *a){if(st && a && a->reference!=AW_ACTOR_PLAYER_REF)changed(a);}
/* OWN-LIST-REGEN-NOT-ACTING-70 (aw_actorstate.h) */
int AW_ActorRecordSlots(void){return st?RECORDS():0;}
aw_actor_t *AW_ActorRecordAt(int i){
    aw_actor_t *a;
    if(!st || i<0 || i>=RECORDS())return NULL;
    a=REC(i);
    return (a->flags&AWL_USED)?a:NULL;
}

/* --- stats --- */
static float clampf(float v,float lo,float hi){return v<lo?lo:v>hi?hi:v;}
static short to_short(float v){v=clampf(v,-32768.0f,32767.0f);return (short)(v<0?v-0.5f:v+0.5f);}
static int dynamic(int stat){return stat>=AWA_HEALTH && stat<=AWA_FATIGUE?stat-AWA_HEALTH:-1;}
/* the behaviour rating STAT (Fight, Flee or Alarm: a byte each; Hello is a->hello, 16 bits) */
static unsigned char *rating(aw_actor_t *a,int stat){return stat==AWA_FIGHT?&a->fight:stat==AWA_FLEE?&a->flee:&a->alarm;}
float AW_ActorStat(const aw_actor_t *a,int stat){
    int d=dynamic(stat);
    if(!a)return 0;
    if(stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8){
        float v=(float)a->attr_base[stat]+a->attr_mod[stat];return v<0?0:v;}
    if(stat>=AWA_SKILL && stat<AWA_SKILL+27){
        float v=(float)a->skill_base[stat-AWA_SKILL]+a->skill_mod[stat-AWA_SKILL];return v<0?0:v;}
    if(d>=0){
        /* GetMagicka never reads below 0 (OpenMW OpGetDynamic) */
        return d==1 && a->dyn_cur[1]<0?0:a->dyn_cur[d];
    }
    switch(stat){
    case AWA_LEVEL:return a->level;
    case AWA_HELLO:return a->hello;   /* GetHello: the whole value (OpenMW 0.53 aiextensions.cpp OpGetAiSetting) */
    case AWA_FIGHT:return a->fight;
    case AWA_FLEE:return a->flee;
    case AWA_ALARM:return a->alarm;
    case AWA_DISPOSITION:return a->kind==0?a->disposition:0;
    case AWA_DEAD:return (a->flags&AWL_DEAD)?1:0;
    }
    return 0;
}
/* DynamicStat::setCurrent (OpenMW stat.cpp): an increase stops at the base unless ABOVE; a decrease stops at 0
 * unless BELOW. */
static void set_current(aw_actor_t *a,int d,float value,int below,int above){
    float *cur=&a->dyn_cur[d],base=a->dyn_base[d];
    if(value>*cur){
        if(value<=base || above)*cur=value;
        else if(*cur>base)return;
        else *cur=base;
    }else if(value>0 || below)*cur=value;
    else if(*cur>0)*cur=0;
}
void AW_ActorSetStat(aw_actor_t *a,int stat,float value){
    int d=dynamic(stat);
    if(!a)return;
    if(stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8){
        /* SetStrength etc.: the base, the modifier and the damage cleared (setBase(value, true)) */
        a->attr_base[stat]=to_short(value);a->attr_mod[stat]=0;
    }else if(stat>=AWA_SKILL && stat<AWA_SKILL+27){
        if(a->kind!=0)return;                      /* creatures have no skills of their own to set */
        a->skill_base[stat-AWA_SKILL]=to_short(value);a->skill_mod[stat-AWA_SKILL]=0;
    }else if(d>=0){
        /* SetHealth etc.: the base, then the current to it (may rise above, OpenMW OpSetDynamic) */
        a->dyn_base[d]=value;set_current(a,d,value,1,1);
    }else switch(stat){
    case AWA_LEVEL:a->level=to_short(value);break;
    /* SetHello keeps 0..65535, the record's AIDT range (OpenMW 0.53 setAiSetting keeps it whole; ACTOR-HELLO-CLAMPED-61);
     * the other three are kept in a byte, as the record's AIDT */
    case AWA_HELLO:a->hello=(unsigned short)clampf(value,0,65535);break;
    case AWA_FIGHT:case AWA_FLEE:case AWA_ALARM:*rating(a,stat)=(unsigned char)clampf(value,0,255);break;
    case AWA_DISPOSITION:if(a->kind!=0)return;a->disposition=to_short(value);break;
    default:return;
    }
    changed(a);
}
/* modStat (OpenMW statsextensions.cpp): the modified value clamped to 100 unless fortified, the base 0..100. */
static void mod_stat(short *base_out,short *mod_out,float amount){
    float base=*base_out,modifier=*mod_out,modified=base+modifier,next;
    if((modifier<=0 || base>=100) && amount>0)amount=clampf(100-modified,0,amount);
    next=modified+amount;
    if(next<0){if(modified>=0)next=0;else if(next<modified)next=modified;}
    *base_out=to_short(clampf(base+amount,0,100));
    *mod_out=to_short(next-*base_out);
}
void AW_ActorModStat(aw_actor_t *a,int stat,float value){
    int d=dynamic(stat);
    if(!a)return;
    if(stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8)mod_stat(&a->attr_base[stat],&a->attr_mod[stat],value);
    else if(stat>=AWA_SKILL && stat<AWA_SKILL+27){
        if(a->kind!=0)return;
        mod_stat(&a->skill_base[stat-AWA_SKILL],&a->skill_mod[stat-AWA_SKILL],value);
    }else if(d>=0){
        /* ModHealth etc.: base + VALUE (not below 0, fatigue may), current + VALUE (OpenMW OpModDynamic) */
        float cur=a->dyn_cur[d],base=a->dyn_base[d]+value;
        if(d!=2 && base<0)base=0;
        a->dyn_base[d]=base;set_current(a,d,cur+value,1,1);
    }else switch(stat){
    case AWA_LEVEL:a->level=to_short((float)a->level+value);break;
    case AWA_HELLO:a->hello=(unsigned short)clampf((float)a->hello+value,0,65535);break;   /* ModHello: base + VALUE */
    case AWA_FIGHT:case AWA_FLEE:case AWA_ALARM:
        *rating(a,stat)=(unsigned char)clampf((float)*rating(a,stat)+value,0,255);break;
    case AWA_DISPOSITION:if(a->kind!=0)return;a->disposition=to_short((float)a->disposition+value);break;
    default:return;
    }
    changed(a);
}
void AW_ActorModCurrent(aw_actor_t *a,int stat,float value){
    int d=dynamic(stat);float before;
    if(!a || d<0)return;
    /* ModCurrentHealth etc.: current only, never above the base; fatigue may go below 0 (a knockdown, which the
     * combat layer applies: OpenMW OpModCurrentDynamic) */
    before=a->dyn_cur[d];
    set_current(a,d,before+value,d==2,0);
    if(d==0)AW_ActorHealthDeath(a,(a->flags&AWL_DEAD)!=0,before);   /* under 1: death (MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66) */
    changed(a);
}
/* MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66 (OpenMW 0.51 creaturestats.cpp setDynamic: a current health under 1 is death,
 * whatever the base): a change of A's health from BEFORE that takes a living record (WAS_DEAD: dead before the change)
 * under 1 is its death, once (AW_ActorKill does nothing for a record already dead). A record already under 1 before
 * the change (a body the data places with no health) died no second time. 1: this change killed it, so the caller
 * gives the death a blow's would give (a script's change: aw_mwhost.c host_actor). */
int AW_ActorHealthDeath(aw_actor_t *a,int was_dead,float before){
    if(!a || was_dead || !AW_ACTOR_HEALTH_FELL(before,a->dyn_cur[0]))return 0;
    AW_ActorKill(a);
    return 1;
}
float AW_ActorRatio(const aw_actor_t *a,int stat){
    int d=dynamic(stat);
    if(!a || d<0)return 0;
    return a->dyn_base[d]==0?1.0f:a->dyn_cur[d]/a->dyn_base[d];
}
void (*aw_actor_killed)(const aw_actor_t *a);
void (*aw_actor_died)(const aw_actor_t *a);   /* aw_actorstate.h, DBG-GAME-EVENT-LINES-73 */
void AW_ActorKill(aw_actor_t *a){
    if(!a || (a->flags&AWL_DEAD))return;
    a->flags|=AWL_DEAD|AWL_DIED;
    a->flags&=~AWL_COMBAT;a->fight_ref=0;   /* its fight order ends with it */
    if(a->dyn_cur[0]>0)a->dyn_cur[0]=0;
    if(a->base<st->nactors && st->dead[a->base]<0xFFFF)st->dead[a->base]++;
    changed(a);
    if(aw_actor_killed)aw_actor_killed(a);   /* ESSENTIAL-DEATH-MESSAGE-66: the host's death report */
    if(aw_actor_died)aw_actor_died(a);       /* dbg events' death line */
}
int AW_ActorOnDeath(aw_actor_t *a){
    if(!a || !(a->flags&AWL_DIED))return 0;
    a->flags&=~AWL_DIED;
    return 1;
}
/* MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76 (aw_actorstate.h): the save's death on a record that lost it. The dead count
 * goes up as AW_ActorKill's would (the counts went with the records; before this the laying down of the body gave the
 * same count through AW_ActorKill), never the OnDeath mark or the reports. */
int AW_ActorKillSaved(aw_actor_t *a){
    if(!st || !a || (a->flags&AWL_DEAD))return 0;
    a->flags|=AWL_DEAD;
    a->flags&=~(AWL_DIED|AWL_COMBAT);a->fight_ref=0;
    if(a->dyn_cur[0]>0)a->dyn_cur[0]=0;
    if(a->base<st->nactors && st->dead[a->base]<0xFFFF)st->dead[a->base]++;
    changed(a);
    return 1;
}
int AW_ActorDeadCount(int row){return st && row>=0 && row<st->nactors?st->dead[row]:0;}
/* --- the fight orders (MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68; aw_actorstate.h AWL_COMBAT) --- */
#define ORDERED(a) (((a)->flags&(AWL_USED|AWL_COMBAT|AWL_DEAD))==(AWL_USED|AWL_COMBAT))
void AW_ActorOrder(aw_actor_t *a,uint32_t target){
    if(!a || !st || a->reference==AW_ACTOR_PLAYER_REF)return;
    if(!target){a->flags&=~AWL_COMBAT;a->fight_ref=0;return;}
    if(a->flags&AWL_DEAD)return;
    a->flags|=AWL_COMBAT;a->fight_ref=target;
    changed(a);
}
int AW_ActorOrders(int *cursor,uint32_t *refs,uint32_t *targets,int max){
    int i=cursor?*cursor:0,n=0;
    if(!st){if(cursor)*cursor=0;return 0;}
    if(i<0 || i>=RECORDS())i=0;
    for(;i<RECORDS() && n<max;i++){
        const aw_actor_t *a=REC(i);
        if(!ORDERED(a))continue;
        refs[n]=a->reference;targets[n]=a->fight_ref?a->fight_ref:AW_ACTOR_PLAYER_REF;n++;
    }
    if(cursor)*cursor=i>=RECORDS()?0:i;
    return n;
}
int AW_ActorOrderCount(void){
    int i,n=0;
    if(!st)return 0;
    for(i=0;i<RECORDS();i++)if(ORDERED(REC(i)))n++;
    return n;
}
int AW_ActorOrdersEnd(void){
    int i,n=0;
    if(!st)return 0;
    for(i=0;i<RECORDS();i++)if(REC(i)->flags&AWL_COMBAT){REC(i)->flags&=~AWL_COMBAT;REC(i)->fight_ref=0;n++;}
    return n;
}
int AW_ActorOrdersAgainst(uint32_t target){
    int i,n=0;
    if(!st || !target || target==AW_ACTOR_PLAYER_REF)return 0;
    for(i=0;i<RECORDS();i++){
        aw_actor_t *a=REC(i);
        if((a->flags&AWL_COMBAT) && a->fight_ref==target){a->flags&=~AWL_COMBAT;a->fight_ref=0;n++;}
    }
    return n;
}

/* --- inventory --- */
static int base_count(const aw_actor_t *a,int item,int *equipped){
    aw_actor_base_t b;int i,n=0;unsigned char e[AINV_BYTES];
    if(equipped)*equipped=0;
    if(a->base==AW_ACTOR_NONE || !AW_ActorBase(a->base,&b))return 0;
    if(item==GOLD_ITEM)n+=(int)(b.gold>32767?32767:b.gold);
    for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))break;
        if((int)U16(e)==item){n+=(int16_t)U16(e+2);if(equipped && (e[4]&AWI_INV_EQUIPPED))*equipped=1;}
    }
    return n;
}
int AW_ActorItemCount(const aw_actor_t *a,int item){
    int i,n;
    if(!st || !a || item<0)return 0;
    n=base_count(a,item,NULL);
    for(i=0;i<a->nitems;i++)if(a->items[i].item==item)n+=a->items[i].change;
    return n<0?0:n;
}
/* TRANSACTIONS-AS-ORIGINAL-75 (aw_actorstate.h): GOLD into A's own things */
int AW_ActorGiveGold(aw_actor_t *a,int gold){return a && gold>0 && AW_ActorAddItem(a,GOLD_ITEM,gold);}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_actorstate.h): the gold among A's own things */
int AW_ActorGold(const aw_actor_t *a){return AW_ActorItemCount(a,GOLD_ITEM);}
/* TRANSACTIONS-AS-ORIGINAL-75 (aw_actorstate.h): ITEM's restocking entry in A's record list */
int AW_ActorItemRestocks(const aw_actor_t *a,int item){
    aw_actor_base_t b;int i;unsigned char e[AINV_BYTES];
    if(!st || !a || item<0 || a->base==AW_ACTOR_NONE || !AW_ActorBase(a->base,&b))return 0;
    for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))break;
        if((int)U16(e)==item && (e[4]&AWI_INV_RESTOCKS))return 1;
    }
    return 0;
}
/* room for one more change in the list (*LIST, *N used of *CAPACITY entries of 4 bytes); 0 at AW_ACTOR_ITEMS (255) or
 * AW_ACTOR_CHANGES_ALL, or no memory */
static int change_room(void **list,unsigned char n,unsigned char *capacity){
    int want;void *grown;
    if(n<*capacity)return 1;
    if(*capacity>=AW_ACTOR_ITEMS)return 0;
    want=*capacity?*capacity*2:2;
    if(want>AW_ACTOR_ITEMS)want=AW_ACTOR_ITEMS;
    if(change_entries+want-*capacity>AW_ACTOR_CHANGES_ALL)return 0;
    if(!(grown=AW_TryRealloc(*list,(unsigned long)want*AW_ACTOR_CHANGE_BYTES)))return 0;
    change_entries+=want-*capacity;
    *list=grown;*capacity=(unsigned char)want;
    return 1;
}
void (*aw_actor_item_changed)(const aw_actor_t *a,int item);   /* aw_actorstate.h (v0.0.72) */
static int item_change(aw_actor_t *a,int item,int change){
    int i;
    for(i=0;i<a->nitems;i++)if(a->items[i].item==item)break;
    if(i==a->nitems){
        void *list=a->items;
        if(!change_room(&list,a->nitems,&a->items_capacity))return 0;
        a->items=(struct aw_actor_item_s *)list;
        a->items[i].item=(uint16_t)item;a->items[i].change=0;a->nitems++;
    }
    a->items[i].change=(int16_t)clampf((float)a->items[i].change+change,-32768,32767);
    /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): an entry back at 0 leaves the list with the others in their order (the
     * order the things came in: what the worn set is chosen in, and which of two bound items holds a slot) */
    if(!a->items[i].change){
        a->nitems--;
        memmove(&a->items[i],&a->items[i+1],(size_t)(a->nitems-i)*sizeof(a->items[0]));
    }
    changed(a);
    if(aw_actor_item_changed)aw_actor_item_changed(a,item);   /* a held item that left the record leaves the hand */
    return 1;
}
/* AddItem/RemoveItem: a negative count is read as the unsigned 16-bit number it is (OpenMW), 0 does nothing. */
static int script_count(int count){if(count<0)count=(int)(uint16_t)count;return count;}
static int dresses(const aw_actor_t *a,int item);
static int bound_holds(const aw_actor_t *a,int item);
static void auto_equip(aw_actor_t *a);
static void worn_now(const aw_actor_t *a,uint16_t *slots);
static int worn_taken(aw_actor_t *a,int item,int count,int have,const uint16_t *before,int worn_first);
int AW_ActorAddItem(aw_actor_t *a,int item,int count){
    if(!st || !a || item<0 || (uint32_t)item>=st->aitm.rows)return 0;
    count=script_count(count);
    if(!count)return 1;
    if(!item_change(a,item,count))return 0;
    if(dresses(a,item))auto_equip(a);   /* MWSCRIPT-ADDITEM-NO-EQUIP-68: armour or clothing given puts the set on again */
    return 1;
}
static int remove_item(aw_actor_t *a,int item,int count,int worn_first){
    int have,held,took=0;uint16_t before[AW_ACTOR_SLOTS];
    if(!st || !a || item<0)return 0;
    count=script_count(count);have=AW_ActorItemCount(a,item);
    if(count>have)count=have;
    if(count<=0)return 0;
    held=AW_ActorIsBoundItem(item) && bound_holds(a,item);
    if(a->reference!=AW_ACTOR_PLAYER_REF)worn_now(a,before);
    if(!item_change(a,item,-count))return 0;
    if(a->reference!=AW_ACTOR_PLAYER_REF)took=worn_taken(a,item,count,have,before,worn_first);
    /* a worn piece of armour or clothing the player takes by choice from a living person (a companion's share) is
     * replaced: the set is chosen again from what is left (OpenMW 0.53 inventorystore.cpp remove 588-598 with
     * equipReplacement, which mwgui/inventoryitemmodel.cpp removeItem 67-80 passes; a script's RemoveItem passes none,
     * and a body's search goes through the container's own remove, which has no replacement) */
    if(took && !worn_first && !(a->flags&AWL_DEAD) && dresses(a,item))auto_equip(a);
    /* a bound item a person held goes: the set is chosen again (OpenMW 0.53 spelleffects.cpp removeBoundItem 219-276,
     * for a living actor other than the player that is no werewolf) */
    if(held && count==have && !(a->flags&AWL_DEAD) && a->kind==0 && a->reference!=AW_ACTOR_PLAYER_REF &&
       !(aw_actor_werewolf && aw_actor_werewolf(a->reference)))auto_equip(a);
    return count;
}
/* a script's RemoveItem (OpenMW containerextensions.cpp OpRemoveItem: the store's remove by id, which meets the worn
 * copies first): a worn piece taken leaves its slot empty and nothing is put on in its place */
int AW_ActorRemoveItem(aw_actor_t *a,int item,int count){return remove_item(a,item,count,1);}
/* a copy the player takes by choice (a merchant's ware, a companion's share): the spare copies go first, as the
 * original offers a worn one apart from the rest (a merchant never offers what it wears); a worn one taken is replaced
 * (above) */
int AW_ActorRemoveSpare(aw_actor_t *a,int item,int count){return remove_item(a,item,count,0);}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74, aw_actorstate.h AW_ActorItemSlot): an item's first equipment slot, OpenMW's
 * (0.53 mwclass/weapon.cpp getEquipmentSlots 84-106, armor.cpp 84-109, clothing.cpp 64-99; read, not copied) */
int AW_ActorItemSlot(const aw_item_t *it){
    static const signed char armour[11]={AW_ACTOR_SLOT_HELMET,AW_ACTOR_SLOT_CUIRASS,AW_ACTOR_SLOT_LPAULDRON,
        AW_ACTOR_SLOT_RPAULDRON,AW_ACTOR_SLOT_GREAVES,AW_ACTOR_SLOT_BOOTS,AW_ACTOR_SLOT_LGAUNTLET,AW_ACTOR_SLOT_RGAUNTLET,
        AW_ACTOR_SLOT_LEFT,AW_ACTOR_SLOT_LGAUNTLET,AW_ACTOR_SLOT_RGAUNTLET};
    static const signed char clothing[10]={AW_ACTOR_SLOT_PANTS,AW_ACTOR_SLOT_BOOTS,AW_ACTOR_SLOT_SHIRT,AW_ACTOR_SLOT_BELT,
        AW_ACTOR_SLOT_ROBE,AW_ACTOR_SLOT_RGAUNTLET,AW_ACTOR_SLOT_LGAUNTLET,AW_ACTOR_SLOT_SKIRT,AW_ACTOR_SLOT_LRING,
        AW_ACTOR_SLOT_AMULET};
    if(!it)return -1;
    if(it->kind==AWK_WEAPON)return it->type>13?-1:it->type>=12?AW_ACTOR_SLOT_AMMUNITION:AW_ACTOR_SLOT_RIGHT;
    if(it->kind==AWK_ARMOR)return it->type<11?armour[it->type]:-1;
    if(it->kind==AWK_CLOTHING)return it->type<10?clothing[it->type]:-1;
    return -1;
}
/* The bound items' rows the host named (aw_mwhost.c bound_row, the first time an actor has an entry of the effect) and
 * each one's slot, read once: kept for the run as the host keeps the rows (the ids come from the game settings and the
 * rows from the build; neither changes in play), at most BOUND_ROWS */
#define BOUND_ROWS 16
static int bound_count;static uint16_t bound_item[BOUND_ROWS];static signed char bound_slot[BOUND_ROWS];
void AW_ActorBoundItem(int item){
    aw_item_t it;int i;
    if(!st || item<0 || (uint32_t)item>=st->aitm.rows)return;
    for(i=0;i<bound_count;i++)if(bound_item[i]==(uint16_t)item)return;
    if(bound_count>=BOUND_ROWS || !AW_ActorItem(item,&it))return;
    bound_item[bound_count]=(uint16_t)item;bound_slot[bound_count]=(signed char)AW_ActorItemSlot(&it);bound_count++;
}
static int bound_index(int item){
    int i;
    for(i=0;i<bound_count;i++)if(bound_item[i]==(uint16_t)item)return i;
    return -1;
}
int AW_ActorIsBoundItem(int item){return item>=0 && bound_index(item)>=0;}
/* The slots its bound items take on A (a record other than the player's: the player's own equipment is the inventory's,
 * aw_bound.c): no read, a look at its change list (no actor's own list names a bound item: tools/mwscript/actors.py
 * bound_items_carried) */
unsigned long AW_ActorBoundSlots(const aw_actor_t *a){
    unsigned long bits=0;int i,k;
    if(!a || !bound_count || a->reference==AW_ACTOR_PLAYER_REF)return 0;
    for(i=0;i<a->nitems;i++)
        if(a->items[i].change>0 && (k=bound_index(a->items[i].item))>=0 && bound_slot[k]>=0)bits|=1ul<<bound_slot[k];
    return bits;
}
/* 1 when the bound item ITEM holds its slot on A: carried, and no bound item later in its change list takes the same slot
 * (two bound weapons: the later one given is in the hand, as OpenMW's ActionEquip puts the later one in the occupied
 * slot; the change list keeps the order of the gifts, unless a removal moved its last entry into the hole) */
static int bound_holds(const aw_actor_t *a,int item){
    int i,k=bound_index(item),slot,j;
    if(k<0 || (slot=bound_slot[k])<0 || !a || a->reference==AW_ACTOR_PLAYER_REF)return 0;
    for(i=0;i<a->nitems && a->items[i].item!=(uint16_t)item;i++);
    if(i==a->nitems || a->items[i].change<=0)return 0;
    for(i++;i<a->nitems;i++)if(a->items[i].change>0 && (j=bound_index(a->items[i].item))>=0 && bound_slot[j]==slot)return 0;
    return 1;
}
/* 1 when ITEM, worn or held from the record's own list, gave way in its slot to a bound item of BITS (one item read,
 * only while a bound item is carried) */
static int bound_displaces(unsigned long bits,int item){
    aw_item_t it;int slot;
    return bits && !AW_ActorIsBoundItem(item) && AW_ActorItem(item,&it) && (slot=AW_ActorItemSlot(&it))>=0 &&
           (bits>>slot&1ul);
}
/* the equipped marks of AW_ActorItems with its bound items: a carried bound item worn, what its slot held not */
static void bound_marks(const aw_actor_t *a,const int *items,int *equipped,int n){
    unsigned long bits=AW_ActorBoundSlots(a);int i;
    if(!bits)return;
    for(i=0;i<n;i++)
        equipped[i]=AW_ActorIsBoundItem(items[i])?bound_holds(a,items[i]):bound_displaces(bits,items[i])?0:equipped[i];
}

/* --- MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74, aw_actorstate.h AW_ActorWornSlots): what a person wears --- */
#define NO_ITEM 0xFFFFu
static worn_t *worn_find(const aw_actor_t *a){
    int i;
    for(i=0;i<worn_used;i++)if(worn_list[i].owner==a)return &worn_list[i];
    return NULL;
}
static worn_t *worn_of(const aw_actor_t *a){return a && (a->flags&AWL_WORN)?worn_find(a):NULL;}
static void worn_drop(aw_actor_t *a){
    worn_t *w=worn_find(a);
    a->flags&=~AWL_WORN;
    if(w)*w=worn_list[--worn_used];
    if(!worn_used && worn_list){
        free(worn_list);worn_list=NULL;change_entries-=worn_room*WORN_CHANGES;worn_room=0;}
}
/* the base list's entries flagged BIT in their slots. An entry's own slot when the builder wrote one (the last byte:
 * slot + 1, bit 5 the right ring too; a person's start set since v0.0.74, the original's autoEquip of its list), else
 * its item's first slot, the first entry of a slot holding it (a ring the left ring, then the right; an entry of two
 * rings or more both when the right one stays empty, as the original puts the second copy on); CARRIED: only what A
 * still carries */
static void flagged_slots(const aw_actor_t *a,uint16_t *out,int carried,unsigned bit){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];aw_item_t it;int i,k,item,left=-1,have=0;
    for(k=0;k<SLOTS;k++)out[k]=NO_ITEM;
    if(!st || a->base==AW_ACTOR_NONE || !AW_ActorBase(a->base,&b))return;
    for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))break;
        item=(int)U16(e);
        if(!(e[4]&bit) || (carried && (have=AW_ActorItemCount(a,item))<=0))continue;
        if(e[5] && bit==AWI_INV_EQUIPPED){
            k=(e[5]&31)-1;
            if(k<0 || k>=SLOTS)continue;
            if(out[k]==NO_ITEM)out[k]=(uint16_t)item;
            if((e[5]&32) && out[AW_ACTOR_SLOT_RRING]==NO_ITEM && (!carried || have>=2))out[AW_ACTOR_SLOT_RRING]=(uint16_t)item;
            continue;
        }
        if(!AW_ActorItem(item,&it) || (k=AW_ActorItemSlot(&it))<0)continue;
        if(k==AW_ACTOR_SLOT_LRING && out[k]!=NO_ITEM)k=AW_ACTOR_SLOT_RRING;
        if(out[k]!=NO_ITEM)continue;
        out[k]=(uint16_t)item;
        if(k==AW_ACTOR_SLOT_LRING)left=(int16_t)U16(e+2);
    }
    if(left>=2 && out[AW_ACTOR_SLOT_RRING]==NO_ITEM && (!carried || AW_ActorItemCount(a,out[AW_ACTOR_SLOT_LRING])>=2))
        out[AW_ACTOR_SLOT_RRING]=out[AW_ACTOR_SLOT_LRING];
}
/* the start set: the base list's worn entries in their slots (flagged_slots) */
static void start_slots(const aw_actor_t *a,uint16_t *out,int carried){flagged_slots(a,out,carried,AWI_INV_EQUIPPED);}
/* the set A wears now: its worn record, else its start set of what it still carries */
static void worn_now(const aw_actor_t *a,uint16_t *slots){
    const worn_t *w=worn_of(a);
    if(w)memcpy(slots,w->slot,sizeof(w->slot));
    else start_slots(a,slots,1);
}
/* A wears SLOTS from now on: kept as its worn record where it differs from its start set, the record dropped where it
 * does not; 0 when there is no room for it (A keeps what it wore) */
static int worn_set(aw_actor_t *a,const uint16_t *slots){
    uint16_t start[SLOTS];worn_t *w;
    start_slots(a,start,0);
    if(!memcmp(start,slots,sizeof(start))){
        if(a->flags&AWL_WORN){worn_drop(a);changed(a);}
        return 1;
    }
    if(!(w=worn_find(a))){
        if(worn_used==worn_room){
            int want=worn_room?worn_room*2:4;worn_t *grown;
            if(change_entries+(want-worn_room)*WORN_CHANGES>AW_ACTOR_CHANGES_ALL ||
               !(grown=(worn_t *)AW_TryRealloc(worn_list,(unsigned long)want*sizeof(worn_t))))return 0;
            change_entries+=(want-worn_room)*WORN_CHANGES;worn_list=grown;worn_room=want;
        }
        w=&worn_list[worn_used++];w->owner=a;
    }
    memcpy(w->slot,slots,sizeof(w->slot));
    a->flags|=AWL_WORN;changed(a);
    return 1;
}
int AW_ActorWornSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]){
    uint16_t now[SLOTS];int k;
    for(k=0;k<SLOTS;k++)slots[k]=-1;
    if(!st || !a)return 0;
    worn_now(a,now);
    for(k=0;k<SLOTS;k++)slots[k]=now[k]==NO_ITEM?-1:(int)now[k];
    return worn_of(a)!=NULL;
}
/* worn copies of ITEM in SLOTS (an arrow, a bolt or a thrown weapon is worn as its whole stack: COUNT) */
static int worn_copies(const uint16_t *slots,int item,int count){
    aw_item_t it;int k,n=0;
    for(k=0;k<SLOTS;k++)if(slots[k]==(uint16_t)item)n++;
    if(n && AW_ActorItem(item,&it) && it.kind==AWK_WEAPON && it.type>=11)n=count;
    return n<count?n:count;
}
/* AW_ActorItems' equipped marks as worn copies (a merchant offers the rest, OpenMW 0.53 mwgui/tradeitemmodel.cpp:
 * what it wears is not for sale): from the worn record when A has one; a worn entry of its start set 1 or more */
static void worn_marks(const aw_actor_t *a,const int *items,const int *counts,int *equipped,int n){
    uint16_t now[SLOTS];int i,k,record=worn_of(a)!=NULL;
    if(!record){for(i=0;i<n && !equipped[i];i++);if(i==n)return;}
    worn_now(a,now);
    for(i=0;i<n;i++){
        k=worn_copies(now,items[i],counts[i]);
        if(record)equipped[i]=k;
        else if(equipped[i])equipped[i]=k>1?k:1;
    }
}
/* COUNT of ITEM taken from A (HAVE before; BEFORE the set it wore): a worn copy taken leaves its slot empty, in slot
 * order (the left ring before the right); WORN_FIRST takes worn copies before spare ones; a worn stack (rounds, a
 * thrown weapon) leaves its slot when none is left. Nothing is put on in its place here (OpenMW 0.53
 * InventoryStore::remove 567-600: a replacement only when asked for, which RemoveItem never does; remove_item asks for
 * it on the player's pick). 1 when a worn copy went. */
static int worn_taken(aw_actor_t *a,int item,int count,int have,const uint16_t *before,int worn_first){
    uint16_t now[SLOTS];aw_item_t it;int k,copies=0,off;
    memcpy(now,before,sizeof(now));
    for(k=0;k<SLOTS;k++)if(now[k]==(uint16_t)item)copies++;
    if(!copies)return 0;
    if(AW_ActorItem(item,&it) && it.kind==AWK_WEAPON && it.type>=11)off=count>=have?copies:0;
    else off=worn_first?count:count-(have-copies);
    if(off<=0)return 0;
    for(k=0;k<SLOTS && off>0;k++)if(now[k]==(uint16_t)item){now[k]=NO_ITEM;off--;}
    (void)worn_set(a,now);
    return 1;
}

/* The rule that puts the set on (OpenMW 0.53 inventorystore.cpp autoEquip 506-537 with autoEquipWeapon 233-388 and
 * autoEquipArmor 390-504; mwclass/weapon.cpp, armor.cpp, clothing.cpp canBeEquipped; read, not copied) */
static int armour_class(const aw_item_t *it){
    /* iHelmWeight .. iShieldWeight, fLightMaxMod 0.6, fMedMaxMod 0.9 (Morrowind's) for a table before the class bits */
    static const unsigned char weight_of[11]={5,30,10,10,15,20,5,5,15,5,5};
    int c=(it->flags>>2)&3;float limit;
    if(c || !(it->weight>0) || it->type>10)return c;
    limit=(float)weight_of[it->type];
    return it->weight<=limit*0.6f+0.0005f?1:it->weight<=limit*0.9f+0.0005f?2:3;
}
static const unsigned char armour_skill[4]={0,21,2,3};   /* light, medium, heavy armour */
float AW_ActorItemArmor(const aw_actor_t *a,const aw_item_t *it){
    int c;
    if(!st || !a || !it || it->kind!=AWK_ARMOR)return 0;
    if(!(c=armour_class(it)))return (float)it->rating;
    return (float)it->rating*AW_ActorStat(a,AWA_SKILL+armour_skill[c])/st->rule[2];
}
float AW_ActorArmorSkills(const aw_item_t *it,const unsigned char *skills,int *klass){
    int c;
    if(klass)*klass=0;
    if(!st || !it || !skills || it->kind!=AWK_ARMOR)return 0;
    if(!(c=armour_class(it)))return (float)it->rating;   /* it weighs nothing: light (getEquipmentSkill) */
    if(klass)*klass=c-1;
    return (float)it->rating*(float)skills[armour_skill[c]]/st->rule[2];
}
int AW_ActorSheetSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]){
    uint16_t own[SLOTS];int k;
    for(k=0;k<SLOTS;k++)slots[k]=-1;
    if(!st || !a)return 0;
    flagged_slots(a,own,0,st->sheet_bit);
    for(k=0;k<SLOTS;k++)slots[k]=own[k]==NO_ITEM?-1:(int)own[k];
    return 1;
}
/* the rating of the armour piece ITEM for SKILLS (RATE's, else the table's rule; *KLASS its class), -1 not armour */
static float worn_piece(int item,const unsigned char *skills,float (*rate)(int,const unsigned char *,int *),int *klass,
                        aw_actor_worn_change_t *out){
    aw_item_t it;float v;
    *klass=-1;
    if(item<0 || !AW_ActorItem(item,&it) || it.kind!=AWK_ARMOR)return -1;
    v=rate?rate(item,skills,klass):-1;
    if(v<0){if(rate)out->unknown++;v=AW_ActorArmorSkills(&it,skills,klass);}
    return v;
}
int AW_ActorWornChange(const aw_actor_t *a,const unsigned char *skills,float unarmored,int one_hand,
                       float (*rate)(int item,const unsigned char *skills,int *klass),aw_actor_worn_change_t *out){
    /* the slots' weights (OpenMW 0.53 mwclass/npc.cpp getArmorRating 1025-1070) and the hit slots' order (aw_combat.h
     * AW_CombatArmorHitSlot) */
    static const struct {unsigned char slot,hit;float weight;} piece[9]={{AW_ACTOR_SLOT_CUIRASS,0,.3f},
        {AW_ACTOR_SLOT_HELMET,1,.1f},{AW_ACTOR_SLOT_GREAVES,2,.1f},{AW_ACTOR_SLOT_BOOTS,3,.1f},
        {AW_ACTOR_SLOT_LPAULDRON,4,.1f},{AW_ACTOR_SLOT_RPAULDRON,5,.1f},{AW_ACTOR_SLOT_LGAUNTLET,6,.05f},
        {AW_ACTOR_SLOT_RGAUNTLET,7,.05f},{AW_ACTOR_SLOT_LEFT,8,.1f}};
    int sheet[SLOTS],now[SLOTS],i,k,slot,was,is,klass;aw_item_t it;float before,after;
    if(!out)return 0;
    memset(out,0,sizeof(*out));out->shield=-2;
    if(!st || !a || !skills)return 0;
    (void)AW_ActorSheetSlots(a,sheet);
    (void)AW_ActorWornSlots(a,now);
    if(AW_ActorBoundSlots(a))for(i=0;i<a->nitems;i++){   /* its bound pieces on top, the later of two in one slot */
        int item=a->items[i].item;
        if(a->items[i].change>0 && AW_ActorIsBoundItem(item) && AW_ActorItem(item,&it) && it.kind==AWK_ARMOR &&
           (slot=AW_ActorItemSlot(&it))>=0)now[slot]=item;
    }
    for(k=0;k<9;k++){
        slot=piece[k].slot;was=sheet[slot];is=now[slot];
        /* a sheet whose weapon takes both hands has no shield (tools/prepare_combat.py equipment); a bound one still
         * goes on (actionequip.cpp: the weapon gives way to it), its own shield not */
        if(slot==AW_ACTOR_SLOT_LEFT && !one_hand){was=-1;if(!AW_ActorIsBoundItem(is))is=-1;}
        if(was==is)continue;
        before=worn_piece(was,skills,rate,&klass,out);
        after=worn_piece(is,skills,rate,&klass,out);
        if(before<0 && after<0)continue;   /* no armour either way (shoes for none): the sheet's own */
        if(before<0)before=unarmored;
        if(after<0){after=unarmored;klass=-1;}
        out->armor+=piece[k].weight*(after-before);
        out->mask|=3u<<(2*piece[k].hit);out->hits|=(unsigned int)(klass+1)<<(2*piece[k].hit);
        if(slot==AW_ACTOR_SLOT_LEFT){out->shield=klass>=0?is:-1;out->shield_class=klass>=0?klass:0;}
    }
    return 1;
}
float AW_ActorUnarmoredRating(const aw_actor_t *a){
    float u,r;
    if(!st || !a)return 0;
    u=AW_ActorStat(a,AWA_SKILL+17);
    r=(st->rule[0]*u)*(st->rule[1]*u);
    return r>0?r:0;
}
float AW_ActorArmorRating(const aw_actor_t *a,const int slots[AW_ACTOR_SLOTS]){
    float r[SLOTS],unarmored=AW_ActorUnarmoredRating(a);aw_item_t it;int k;
    for(k=0;k<SLOTS;k++)
        r[k]=slots[k]>=0 && AW_ActorItem(slots[k],&it) && it.kind==AWK_ARMOR?AW_ActorItemArmor(a,&it):unarmored;
    return r[AW_ACTOR_SLOT_CUIRASS]*0.3f+
           (r[AW_ACTOR_SLOT_LEFT]+r[AW_ACTOR_SLOT_HELMET]+r[AW_ACTOR_SLOT_GREAVES]+r[AW_ACTOR_SLOT_BOOTS]+
            r[AW_ACTOR_SLOT_LPAULDRON]+r[AW_ACTOR_SLOT_RPAULDRON])*0.1f+
           (r[AW_ACTOR_SLOT_LGAUNTLET]+r[AW_ACTOR_SLOT_RGAUNTLET])*0.05f;
}
int (*aw_actor_werewolf)(uint32_t reference);
/* 1 when adding ITEM to A puts A's set on again (inventorystore.cpp add 139-160): armour or clothing given to a person
 * other than the player that is not a werewolf now; a bound item is put on by its own rule (AW_ActorBoundSlots) */
static int dresses(const aw_actor_t *a,int item){
    aw_item_t it;
    return a->kind==0 && a->reference!=AW_ACTOR_PLAYER_REF && !AW_ActorIsBoundItem(item) && AW_ActorItem(item,&it) &&
           (it.kind==AWK_ARMOR || it.kind==AWK_CLOTHING) && !(aw_actor_werewolf && aw_actor_werewolf(a->reference));
}
#define ITEM_HEAD 0x10
#define ITEM_FOOT 0x20
typedef struct {uint16_t item;short count;aw_item_t it;} candidate_t;
static int run_count(const aw_actor_t *a,const unsigned char *e,int entries,int item,int *equipped);
/* A's weapons, armour and clothing in the order the original's store lists them (its record's list, then what came
 * after it; one entry per item), with their counts; up to MAX; -1 no memory */
static int candidates(const aw_actor_t *a,candidate_t *c,int max){
    aw_actor_base_t b;unsigned char *run=NULL;int entries=0,i,j,n=0,item,count,worn;
    if(a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b) && b.inv_count>0){
        if(!(run=(unsigned char *)AW_TryMalloc((unsigned long)b.inv_count*AINV_BYTES)))return -1;
        if(fetch(st->ainv.offset+(uint32_t)b.inv_first*AINV_BYTES,run,(uint32_t)b.inv_count*AINV_BYTES))entries=b.inv_count;
    }
    for(i=0;i<entries+a->nitems && n<max;i++){
        if(i<entries)item=(int)U16(run+i*AINV_BYTES);
        else if(a->items[i-entries].change>0)item=a->items[i-entries].item;
        else continue;
        if(item==GOLD_ITEM || AW_ActorIsBoundItem(item))continue;
        for(j=0;j<n && c[j].item!=(uint16_t)item;j++);
        if(j<n || (count=run_count(a,run,entries,item,&worn))<=0 || !AW_ActorItem(item,&c[n].it) ||
           (c[n].it.kind!=AWK_WEAPON && c[n].it.kind!=AWK_ARMOR && c[n].it.kind!=AWK_CLOTHING))continue;
        c[n].item=(uint16_t)item;c[n].count=(short)(count>32767?32767:count);n++;
    }
    free(run);
    return n;
}
/* the weapon skill of an ESM weapon type (short blade 22, long blade 5, blunt 4, spear 7, axe 6, marksman 23), -1 a
 * round */
static int weapon_skill(int type){
    static const signed char skill[12]={22,5,5,4,4,4,7,6,6,23,23,23};
    return type>=0 && type<12?skill[type]:-1;
}
#define AUTO_MAX 256
/* inventorystore.cpp autoEquipWeapon: the weapon of the best weapon skill above 0 (long blade, axe, spear, short blade,
 * marksman, blunt on a tie), the one with the highest maximum damage of any attack (the later on a tie); a bow or a
 * crossbow only with its rounds (the arrows or bolts of the highest chop, the later on a tie), else the next skill; a
 * weapon worn out (a condition of 0) is not taken up */
static void auto_weapon(const aw_actor_t *a,const candidate_t *c,int n,short *slot){
    static const unsigned char order[6]={5,6,7,22,23,4};
    int i,j,best,w,arrow=-1,bolt=-1,arrow_max=0,bolt_max=0,type;unsigned char visited[6];float most,v;int dmax;
    memset(visited,0,sizeof(visited));
    for(i=0;i<n;i++){
        if(c[i].it.kind!=AWK_WEAPON)continue;
        if(c[i].it.type==12 && c[i].it.damage[1]>=arrow_max){arrow_max=c[i].it.damage[1];arrow=i;}
        else if(c[i].it.type==13 && c[i].it.damage[1]>=bolt_max){bolt_max=c[i].it.damage[1];bolt=i;}
    }
    for(;;){
        for(best=-1,most=0,j=0;j<6;j++)
            if((v=AW_ActorStat(a,AWA_SKILL+order[j]))>most && !visited[j]){most=v;best=j;}
        if(best<0)return;
        for(w=-1,dmax=0,i=0;i<n;i++){
            if(c[i].it.kind!=AWK_WEAPON || c[i].it.type>=12 || weapon_skill(c[i].it.type)!=order[best])continue;
            if(c[i].it.damage[1]>=dmax){dmax=c[i].it.damage[1];w=i;}
            if(c[i].it.damage[3]>=dmax){dmax=c[i].it.damage[3];w=i;}
            if(c[i].it.damage[5]>=dmax){dmax=c[i].it.damage[5];w=i;}
        }
        if(w>=0 && (c[w].it.type>10 || c[w].it.health>0)){
            type=c[w].it.type;
            if(type==9 || type==10){
                if((type==9?arrow:bolt)>=0){slot[AW_ACTOR_SLOT_AMMUNITION]=(short)(type==9?arrow:bolt);
                    slot[AW_ACTOR_SLOT_RIGHT]=(short)w;return;}
            }else{slot[AW_ACTOR_SLOT_RIGHT]=(short)w;slot[AW_ACTOR_SLOT_AMMUNITION]=-1;return;}
        }
        visited[best]=1;
    }
}
/* inventorystore.cpp autoEquipArmor for a person: the armour first, then the clothing, each in the store's order; an
 * armour piece rated at or under the unarmoured rating is left; what cannot be worn is left (a worn-out armour piece; a
 * helm or anything for the feet on a beast race); a piece goes into its first slot that is free or that it beats:
 * armour over clothing, over armour of the same type by its rating, over armour of a later type; clothing over
 * clothing only, by its value (the left ring only when the right one is worth more than it). A second copy of a piece
 * put on is the store's later entry (the original parts the stack), so two rings fill both hands. */
#define AUTO_QUEUE (AUTO_MAX+SLOTS*2)
typedef struct {candidate_t c[AUTO_MAX];short queue[AUTO_QUEUE],left[AUTO_QUEUE];} auto_work_t;
static void auto_armour(const aw_actor_t *a,auto_work_t *work,int n,short *slot,int beast){
    const candidate_t *c=work->c;short *queue=work->queue,*left=work->left;int q,used,pass,i,k,s,o,slots[2],kind;
    float unarmored=AW_ActorUnarmoredRating(a);
    for(pass=0;pass<2;pass++){
        kind=pass?AWK_CLOTHING:AWK_ARMOR;
        for(used=0,i=0;i<n;i++)if(c[i].it.kind==kind){queue[used]=(short)i;left[used]=c[i].count;used++;}
        for(q=0;q<used;q++){
            const aw_item_t *it=&c[i=queue[q]].it;
            if(kind==AWK_ARMOR && (AW_ActorItemArmor(a,it)<=unarmored || it->health==0))continue;
            if(beast && (it->flags&(ITEM_HEAD|ITEM_FOOT)))continue;
            if((slots[0]=AW_ActorItemSlot(it))<0)continue;
            slots[1]=slots[0]==AW_ACTOR_SLOT_LRING?AW_ACTOR_SLOT_RRING:-1;
            for(k=0;k<2 && (s=slots[k])>=0;k++){
                if((o=slot[s])>=0){
                    const aw_item_t *old=&c[o].it;
                    if(kind==AWK_CLOTHING){
                        if(old->kind!=AWK_CLOTHING)continue;
                        if(s==AW_ACTOR_SLOT_LRING){
                            if(slot[AW_ACTOR_SLOT_RRING]<0 || c[slot[AW_ACTOR_SLOT_RRING]].it.speed<=old->speed)continue;
                        }
                        if(it->speed<=old->speed)continue;
                    }else if(old->kind==AWK_ARMOR){
                        if(old->type==it->type){if(AW_ActorItemArmor(a,it)<=AW_ActorItemArmor(a,old))continue;}
                        else if(old->type<it->type)continue;
                    }
                }
                if(left[q]>1 && used<AUTO_QUEUE){queue[used]=(short)i;left[used]=(short)(left[q]-1);used++;}
                slot[s]=(short)i;
                break;
            }
        }
    }
}
/* the set the rule chooses from what A carries (inventorystore.cpp autoEquip: from empty slots, the weapon, then the
 * armour and clothing) into NOW; 0 no memory. The builder starts a person with the same rule (tools/mwscript/actors.py
 * start_slots_of, in the same single-precision steps). */
static int auto_slots(const aw_actor_t *a,uint16_t *now){
    auto_work_t *work;short slot[SLOTS];aw_actor_base_t b;int n,k;
    if(!(work=(auto_work_t *)AW_TryMalloc(sizeof(auto_work_t))))return 0;
    if((n=candidates(a,work->c,AUTO_MAX))<0){free(work);return 0;}
    for(k=0;k<SLOTS;k++)slot[k]=-1;
    auto_weapon(a,work->c,n,slot);
    auto_armour(a,work,n,slot,a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b) && b.beast);
    for(k=0;k<SLOTS;k++)now[k]=slot[k]<0?NO_ITEM:work->c[slot[k]].item;
    free(work);
    return 1;
}
/* A's set chosen again from what it carries, kept as its worn record (bound items keep their slots over it,
 * AW_ActorBoundSlots) */
static void auto_equip(aw_actor_t *a){
    uint16_t now[SLOTS];
    if(!st || a->kind!=0 || a->reference==AW_ACTOR_PLAYER_REF)return;
    if(auto_slots(a,now))(void)worn_set(a,now);
}
int AW_ActorAutoSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]){
    uint16_t now[SLOTS];int k;
    for(k=0;k<SLOTS;k++)slots[k]=-1;
    if(!st || !a || !auto_slots(a,now))return 0;
    for(k=0;k<SLOTS;k++)slots[k]=now[k]==NO_ITEM?-1:(int)now[k];
    return 1;
}
int AW_ActorSheetApart(const aw_actor_t *a){
    aw_actor_base_t b;
    return st && a && a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b) && b.sheet_apart;
}
/* The bound effects among A's castable spells: bit k for effect AW_ACTOR_BOUND_FIRST+k. Its list is its base list
 * (its row and its spell run: two reads) and the spells its changes added (a spell a script removed still counts:
 * at worst a model is loaded that is not used). Each spell's effects are read once in the table's life and kept as
 * one u16 per ASPT row (bit 15: read; the memory taken at the first ask, freed with the table): after the first actor
 * that knows a spell, an ask costs the two reads of the list. */
#define BOUND_SPELL_READ 0x8000u
static int spell_type(int spell);   /* below, with the spells */
static int base_rows(const aw_actor_t *a,int spell,int *out,int max);
int AW_ActorBoundEffects(const aw_actor_t *a){
    static int rows[128];aw_spell_effect_t e[AW_MADE_EFFECTS];int n,i,k,m,bits=0,max=(int)(sizeof(rows)/sizeof(*rows));
    if(!st || !a || !st->aspt.rows)return 0;
    if(!st->bound_spells){
        if(!(st->bound_spells=(uint16_t *)AW_TryMalloc((unsigned long)st->aspt.rows*sizeof(uint16_t))))return 0;
        memset(st->bound_spells,0,(size_t)st->aspt.rows*sizeof(uint16_t));
    }
    n=base_rows(a,-1,rows,max);
    for(i=0;i<a->nspells && n<max;i++)if(a->spells[i].change>0)rows[n++]=a->spells[i].spell;
    for(i=0;i<n;i++){
        uint16_t *mark;
        if(rows[i]<0 || (uint32_t)rows[i]>=st->aspt.rows)continue;
        mark=&st->bound_spells[rows[i]];
        if(!(*mark&BOUND_SPELL_READ)){
            *mark=BOUND_SPELL_READ;
            if(spell_type(rows[i])==0){   /* a spell (aw_cast.h AW_SPELL_TYPE_SPELL): the kind a fight casts */
                m=AW_ActorSpellEffects(rows[i],e,AW_MADE_EFFECTS);
                for(k=0;k<m;k++)
                    if(e[k].effect>=AW_ACTOR_BOUND_FIRST && e[k].effect<=AW_ACTOR_BOUND_LAST)
                        *mark|=(uint16_t)(1u<<(e[k].effect-AW_ACTOR_BOUND_FIRST));
            }
        }
        bits|=(int)(*mark&~BOUND_SPELL_READ);
    }
    return bits;
}
int AW_ActorEquipped(const aw_actor_t *a,int entry){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];
    if(!st || !a || a->base==AW_ACTOR_NONE || !AW_ActorBase(a->base,&b) || entry<0 || entry>=b.inv_count)return 0;
    if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+entry)*AINV_BYTES,e,AINV_BYTES))return 0;
    /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): a record that wears another set than its start set: that set */
    if(worn_of(a))return AW_ActorWearsItem(a,(int)U16(e));
    /* a worn item the scripts removed is no longer worn; nor one whose slot a bound item took (v0.0.74) */
    return (e[4]&AWI_INV_EQUIPPED) && AW_ActorItemCount(a,(int)U16(e))>0 &&
           !bound_displaces(AW_ActorBoundSlots(a),(int)U16(e));
}
int AW_ActorWearsItem(const aw_actor_t *a,int item){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];int i;unsigned long bits;
    if(!st || !a || item<0)return 0;
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): a bound item it carries is worn (OpenMW spelleffects.cpp addBoundItem
     * 184-217: equipped at once in its slot), and what that slot held from its own list is not */
    bits=AW_ActorBoundSlots(a);
    if(bits && AW_ActorIsBoundItem(item))return bound_holds(a,item);
    /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): a record that wears another set than its start set: in a slot of that set
     * no bound item took */
    {const worn_t *w=worn_of(a);
     if(w){for(i=0;i<SLOTS;i++)if(w->slot[i]==(uint16_t)item && !(bits>>i&1ul))return 1;return 0;}}
    if(a->base==AW_ACTOR_NONE || !AW_ActorBase(a->base,&b))return 0;
    for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))return 0;
        if((int)U16(e)==item && (e[4]&AWI_INV_EQUIPPED) && AW_ActorItemCount(a,item)>0)return !bound_displaces(bits,item);
    }
    return 0;
}
/* ACTOR-MECHANICS-USE-STATS-66 row 23 (OpenMW 0.51 mwworld/class.cpp getEncumbrance, containerstore.cpp getWeight):
 * the weight A carries, its base list's entries (a restocking count as its size) and its changes, each count x the
 * item's weight; a levelled entry weighs nothing until it is rolled. About one read per entry and item: once per fight. */
float AW_ActorCarriedWeight(const aw_actor_t *a){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];aw_item_t it;int i,n;float w=0;
    if(!st || !a)return 0;
    if(a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b))for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))break;
        n=(int16_t)U16(e+2);if(n<0)n=-n;
        if(n && AW_ActorItem((int)U16(e),&it) && it.kind!=AWK_LEVELLED && it.weight>0)w+=(float)n*it.weight;
    }
    for(i=0;i<a->nitems;i++)if(a->items[i].change && AW_ActorItem(a->items[i].item,&it) && it.kind!=AWK_LEVELLED && it.weight>0)
        w+=(float)a->items[i].change*it.weight;
    return w>0?w:0;
}
int AW_ActorWeaponType(int row){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];aw_item_t it;
    if(!st || !AW_ActorBase(row,&b) || b.weapon==0xFF || b.weapon>=b.inv_count)return -1;
    if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+b.weapon)*AINV_BYTES,e,AINV_BYTES))return -1;
    if(!AW_ActorItem((int)U16(e),&it) || it.kind!=AWK_WEAPON)return -1;
    return it.type;
}
int AW_ActorWeaponEnchant(int row,int *item){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];aw_item_t it;
    if(item)*item=-1;
    if(!st || !AW_ActorBase(row,&b) || b.weapon==0xFF || b.weapon>=b.inv_count)return AW_ACTOR_NONE;
    if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+b.weapon)*AINV_BYTES,e,AINV_BYTES))return AW_ACTOR_NONE;
    if(!AW_ActorItem((int)U16(e),&it) || it.kind!=AWK_WEAPON)return AW_ACTOR_NONE;
    if(item)*item=(int)U16(e);
    return it.enchant;
}
/* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69: the models the actor of ROW is drawn holding: its record's equipped weapon
 * (the row's weapon entry) into WEAPON and its equipped shield (the worn entry whose item is armour of the shield
 * type) into SHIELD, each the path the item's row names (AITM bytes 30-31, v0.0.69: the item model of its mesh), ""
 * for none. Returns bit 0 a weapon path, bit 1 a shield path; -1 when the table cannot say (no table or row, rows of
 * the size before v0.0.61, or a field that names no item model: a table written before the field, where the two
 * bytes are 0), so the caller keeps what it had. Read once when an actor spawns: the row, its inventory entries and
 * the item row and path string of each held one. The original shows what the inventory's two slots hold (rule from
 * OpenMW apps/openmw/mwrender/npcanimation.cpp showWeapons and showCarriedLeft; read, not copied). */
#define AITM_KIND_WEAPON 1
#define AITM_KIND_ARMOR 2
#define AITM_ARMOR_SHIELD 8
static int held_path(int item,int kind,int type,char out[AW_ACTOR_HELD_PATH]){
    unsigned char r[AITM_BYTES];int index,n;
    out[0]=0;
    if(item<0 || (uint32_t)item>=st->aitm.rows || !fetch(st->aitm.offset+(uint32_t)item*AITM_BYTES,r,AITM_BYTES))return -1;
    if(r[2]!=kind || (type>=0 && r[3]!=type))return 0;
    index=(int)U16(r+30);
    if(index==AW_ACTOR_NONE)return 0;                       /* an item without a mesh */
    if(!string_at(index,out,AW_ACTOR_HELD_PATH,0))return -1;
    n=(int)strlen(out);
    if(n<18 || strncmp(out,"progs/items/m",13) || strcmp(out+n-4,".mdl")){out[0]=0;return -1;}
    return 1;
}
/* the held models and (ROWS not NULL) their item rows: AW_ActorHeldModels's one scan */
static int held_scan(int row,char weapon[AW_ACTOR_HELD_PATH],char shield[AW_ACTOR_HELD_PATH],int *rows){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];int i,k,got=0;
    weapon[0]=shield[0]=0;
    if(rows)rows[0]=rows[1]=-1;
    if(!st || aitm_size()<AITM_BYTES || !AW_ActorBase(row,&b))return -1;
    for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))return -1;
        if(!(e[4]&st->sheet_bit))continue;   /* the sheet's pieces are drawn held (v0.0.74: apart from the start set) */
        if(i==b.weapon){
            if((k=held_path((int)U16(e),AITM_KIND_WEAPON,-1,weapon))<0)return -1;
            if(k){got|=1;if(rows)rows[0]=(int)U16(e);}
        }else if(!(got&2)){
            if((k=held_path((int)U16(e),AITM_KIND_ARMOR,AITM_ARMOR_SHIELD,shield))<0)return -1;
            if(k){got|=2;if(rows)rows[1]=(int)U16(e);}
        }
    }
    return got;
}
int AW_ActorHeldModels(int row,char weapon[AW_ACTOR_HELD_PATH],char shield[AW_ACTOR_HELD_PATH]){
    return held_scan(row,weapon,shield,NULL);
}
int AW_ActorHeldRows(int row,int rows[2]){
    char weapon[AW_ACTOR_HELD_PATH],shield[AW_ACTOR_HELD_PATH];int got=held_scan(row,weapon,shield,rows);
    if(got<0)rows[0]=rows[1]=-1;
    return got;
}
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69 (aw_actorstate.h): the carriable light of ROW's actor. The original takes the
 * first light of the inventory that can be equipped (OpenMW apps/openmw/mwmechanics/actors.cpp updateEquippedLight
 * 1067-1069, std::find_if over the inventory, whose lights keep the order they came in; mwclass/light.cpp
 * canBeEquipped 235-242: only a light with the can-carry flag): the record's list in its order, then what play gave
 * it (A's changes), each with a count above 0 as A counts it (a light taken away or put out in water is gone). */
#define AITM_KIND_OTHER 4
#define AITM_OTHER_CARRIED_LIGHT 1      /* tools/mwscript/actors.py OTHER_CARRIED_LIGHT */
static int light_row(int item,char model[AW_ACTOR_HELD_PATH],int *radius,int *flags){
    unsigned char r[AITM_BYTES];int index,n;
    model[0]=0;
    if(item<0 || (uint32_t)item>=st->aitm.rows || !fetch(st->aitm.offset+(uint32_t)item*AITM_BYTES,r,AITM_BYTES))return -1;
    if(r[2]!=AITM_KIND_OTHER || r[3]!=AITM_OTHER_CARRIED_LIGHT)return 0;
    index=(int)U16(r+30);
    if(index==AW_ACTOR_NONE || !string_at(index,model,AW_ACTOR_HELD_PATH,0))return 0;   /* a light without a mesh */
    n=(int)strlen(model);
    if(n<18 || strncmp(model,"progs/items/m",13) || strcmp(model+n-4,".mdl")){model[0]=0;return 0;}
    *radius=(int)U16(r+6);*flags=(int)U16(r+14);
    return 1;
}
int AW_ActorCarriedLight(const aw_actor_t *a,int row,char model[AW_ACTOR_HELD_PATH],int *radius,int *flags,int *item,
                         int *count){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];int i,k,it,n;
    model[0]=0;*radius=*flags=*count=0;*item=-1;
    if(!st || aitm_size()<AITM_BYTES || !AW_ActorBase(row,&b))return -1;
    for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))return -1;
        it=(int)U16(e);
        if((k=light_row(it,model,radius,flags))<0)return -1;
        if(!k)continue;
        n=a?AW_ActorItemCount(a,it):(int16_t)U16(e+2);
        if(n>0){*item=it;*count=n;return 1;}
    }
    if(a)for(i=0;i<a->nitems;i++){
        it=a->items[i].item;
        if(a->items[i].change<=0 || (k=light_row(it,model,radius,flags))<=0)continue;
        if((n=AW_ActorItemCount(a,it))>0){*item=it;*count=n;return 1;}
    }
    model[0]=0;*radius=*flags=0;
    return 0;
}

/* ARENA-RANGED-NO-AMMO-69: the held model of weapon ITEM (an AITM row) into OUT, as AW_ActorHeldModels gives the
 * equipped one's: 1 a path, 0 none (not a weapon, or no mesh), -1 the table cannot say. For the weapons a ranged
 * fighter may take up when its rounds run out (aw_combat.c spares_of, at its spawn). Declared where it is called. */
int AW_ActorItemHeld(int item,char out[AW_ACTOR_HELD_PATH]);
int AW_ActorItemHeld(int item,char out[AW_ACTOR_HELD_PATH]){
    out[0]=0;
    if(!st || aitm_size()<AITM_BYTES)return -1;
    return held_path(item,AITM_KIND_WEAPON,-1,out);
}

/* --- spells --- */
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: the base list's ASPL run in pieces of BASE_RUN rows, one read each (before, one
 * read a row: a list of 40 spells was 40 reads, and AW_ActorSpells asked each row's presence again, 40 x 41 reads).
 * FOUND: SPELL when >= 0, the call stops at it (1); else every row goes to OUT (MAX); the rows seen. */
#define BASE_RUN 128
/* ACTOR-BASE-SPELL-ASK-READS-DISK-76: every ask about a spell outside the actor's changed list read its ACTB row and
 * its ASPL run again, two disk reads (AW_ActorHasSpell; the scripts' GetSpell and GetSpellEffects): the player's own
 * row and two-row list were read about nine times a script frame in a conversation (the v0.0.76-dev2 load trace at
 * Arrille). A list of BASE_MEMO rows or fewer is read whole and kept: the player's in its own slot, the last other one
 * in the second, so an ask about the same base list again reads nothing. The table is read-only and its rows never
 * change (a reopened table starts empty); the changes a script makes are the actor's own list, asked before this. */
typedef char base_memo_fits[BASE_MEMO<=BASE_RUN?1:-1];
static int base_rows(const aw_actor_t *a,int spell,int *out,int max){
    aw_actor_base_t b;static unsigned char run[2*BASE_RUN];int i=0,k,n=0;base_memo_t *m;
    if(!st || !a || a->base==AW_ACTOR_NONE)return 0;
    m=&st->memo[(int)a->base==st->player_row?0:1];
    if(m->key!=(uint16_t)(a->base+1)){
        if(!AW_ActorBase(a->base,&b))return 0;
        if(b.spell_count>BASE_MEMO){   /* a long list: read in pieces each time, as before */
            while(i<b.spell_count){
                int piece=b.spell_count-i>BASE_RUN?BASE_RUN:b.spell_count-i;
                if(!fetch(st->aspl.offset+2u*(uint32_t)(b.spell_first+i),run,2u*(uint32_t)piece))break;
                for(k=0;k<piece;k++){
                    int row=(int)U16(run+2*k);
                    if(spell>=0){if(row==spell)return 1;continue;}
                    if(n<max)out[n++]=row;
                }
                i+=piece;
            }
            return spell>=0?0:n;
        }
        if(b.spell_count && !fetch(st->aspl.offset+2u*(uint32_t)b.spell_first,run,2u*(uint32_t)b.spell_count))return 0;
        for(k=0;k<b.spell_count;k++)m->row[k]=(uint16_t)U16(run+2*k);
        m->count=b.spell_count;m->key=(uint16_t)(a->base+1);
    }
    for(k=0;k<m->count;k++){
        int row=(int)m->row[k];
        if(spell>=0){if(row==spell)return 1;continue;}
        if(n<max)out[n++]=row;
    }
    return spell>=0?0:n;
}
static int base_spell(const aw_actor_t *a,int spell){return spell>=0 && base_rows(a,spell,NULL,0);}
int AW_ActorBaseSpells(const aw_actor_t *a,int *out,int max){return out && max>0?base_rows(a,-1,out,max):0;}
int AW_ActorBaseSpell(const aw_actor_t *a,int spell){return st && a && base_spell(a,spell);}
int AW_ActorHasSpell(const aw_actor_t *a,int spell){
    int i;
    if(!st || !a || spell<0)return 0;
    for(i=0;i<a->nspells;i++)if(a->spells[i].spell==spell)return a->spells[i].change>0;
    return base_spell(a,spell);
}
static int spell_set(aw_actor_t *a,int spell,int has){
    int i,base;
    if(!st || !a || spell<0 || (uint32_t)spell>=st->aspt.rows)return 0;
    base=base_spell(a,spell);
    for(i=0;i<a->nspells;i++)if(a->spells[i].spell==spell)break;
    if(has && i<a->nspells && a->spells[i].change>0)return 1;   /* added already: it stays, its applied mark too */
    if(base==has){if(i<a->nspells){a->spells[i]=a->spells[--a->nspells];changed(a);}return 1;}
    if(i==a->nspells){
        void *list=a->spells;
        if(!change_room(&list,a->nspells,&a->spells_capacity))return 0;
        a->spells=(struct aw_actor_spell_s *)list;
        a->spells[i].spell=(uint16_t)spell;a->nspells++;}
    a->spells[i].change=(int16_t)(has?1:-1);
    changed(a);
    return 1;
}
/* DBG-GAME-EVENT-LINES-73 (aw_actorstate.h): the change above, told when the actor's list really changed */
void (*aw_actor_spell_changed)(const aw_actor_t *a,int spell,int has);
static int spell_change(aw_actor_t *a,int spell,int has){
    int had,r;
    if(!aw_actor_spell_changed)return spell_set(a,spell,has);
    had=st && a && spell>=0 && (uint32_t)spell<st->aspt.rows && AW_ActorHasSpell(a,spell);
    r=spell_set(a,spell,has);
    if(r && had!=(has!=0))aw_actor_spell_changed(a,spell,has!=0);
    return r;
}
/* GetCommonDisease / GetBlightDisease: any spell of TYPE (the ASPT row's type: 2 blight, 3 disease) among the
 * actor's base list and its changes (rule from OpenMW apps/openmw/mwmechanics/spells.cpp hasCommonDisease and
 * hasBlightDisease: a spell of that type in the actor's spell list) */
static int spell_type(int spell){
    unsigned char e[ASPT_BYTES];
    if(spell<0 || (uint32_t)spell>=st->aspt.rows || !fetch(st->aspt.offset+(uint32_t)spell*ASPT_BYTES,e,ASPT_BYTES))return -1;
    return e[2];
}
int AW_ActorHasSpellType(const aw_actor_t *a,int type){
    aw_actor_base_t b;int i,j,s;unsigned char e[2];
    if(!st || !a)return 0;
    for(i=0;i<a->nspells;i++)if(a->spells[i].change>0 && spell_type(a->spells[i].spell)==type)return 1;
    if(a->base==AW_ACTOR_NONE || !AW_ActorBase(a->base,&b))return 0;
    for(i=0;i<b.spell_count;i++){
        if(!fetch(st->aspl.offset+2u*(uint32_t)(b.spell_first+i),e,2))break;
        s=(int)U16(e);
        for(j=0;j<a->nspells;j++)if(a->spells[j].spell==s)break;
        if(j<a->nspells)continue;                  /* removed (an added one was counted above) */
        if(spell_type(s)==type)return 1;
    }
    return 0;
}
/* A cure (v0.0.57, MWScript Cast of Cure Common Disease / Cure Blight Disease): every spell of TYPE goes from the
 * actor's list (rule from OpenMW apps/openmw/mwmechanics/spells.cpp purgeCommonDisease / purgeBlightDisease).
 * Returns how many were removed. */
int AW_ActorRemoveSpellType(aw_actor_t *a,int type){
    aw_actor_base_t b;int i,s,removed=0;unsigned char e[2];
    if(!st || !a)return 0;
    for(i=a->nspells-1;i>=0;i--)
        if(a->spells[i].change>0 && spell_type(a->spells[i].spell)==type && spell_change(a,a->spells[i].spell,0))removed++;
    if(a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b))
        for(i=0;i<b.spell_count;i++){
            if(!fetch(st->aspl.offset+2u*(uint32_t)(b.spell_first+i),e,2))break;
            s=(int)U16(e);
            if(spell_type(s)==type && AW_ActorHasSpell(a,s) && spell_change(a,s,0))removed++;
        }
    return removed;
}
int AW_ActorAddSpell(aw_actor_t *a,int spell){return spell_change(a,spell,1);}
int AW_ActorRemoveSpell(aw_actor_t *a,int spell){return spell_change(a,spell,0);}
int AW_ActorSpellMark(aw_actor_t *a,int spell,int applied){
    int i;
    if(!a)return 0;
    for(i=0;i<a->nspells;i++)if(a->spells[i].spell==spell && a->spells[i].change>0){
        a->spells[i].change=(int16_t)(applied?AW_ACTOR_SPELL_APPLIED:1);changed(a);return 1;}
    return 0;
}
int AW_ActorSpellApplied(const aw_actor_t *a,int spell){
    int i;
    if(!a)return 0;
    for(i=0;i<a->nspells;i++)if(a->spells[i].spell==spell)return a->spells[i].change==AW_ACTOR_SPELL_APPLIED;
    return 0;
}
/* SPELL-EFFECTS-57 (aw_actorstate.h): a spell of the list whose effects were taken away; a base list's spell gets a
 * change of its own for it (it stays in the list: HasSpell reads every change above 0) */
int AW_ActorSpellSpend(aw_actor_t *a,int spell){
    int i;void *list;
    if(!st || !a || !AW_ActorHasSpell(a,spell))return 0;
    for(i=0;i<a->nspells;i++)if(a->spells[i].spell==spell){a->spells[i].change=AW_ACTOR_SPELL_SPENT;changed(a);return 1;}
    list=a->spells;
    if(!change_room(&list,a->nspells,&a->spells_capacity))return 0;
    a->spells=(struct aw_actor_spell_s *)list;
    a->spells[i].spell=(uint16_t)spell;a->spells[i].change=AW_ACTOR_SPELL_SPENT;a->nspells++;
    changed(a);
    return 1;
}
int AW_ActorSpellSpent(const aw_actor_t *a,int spell){
    int i;
    if(!a)return 0;
    for(i=0;i<a->nspells;i++)if(a->spells[i].spell==spell)return a->spells[i].change==AW_ACTOR_SPELL_SPENT;
    return 0;
}
/* a saved change: added 1, removed -1, applied 2, spent 3 (since v0.0.76) */
static int saved_change(int change){
    return change==1 || change==-1 || change==AW_ACTOR_SPELL_APPLIED || change==AW_ACTOR_SPELL_SPENT;
}

/* --- SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76 (v0.0.76, aw_actorstate.h IDS and the remap): the ids of the rows a save
 * names, and at the load of a save of another table each saved row read as this table's row of the same id. The
 * remap lives from the load's start to its spawn (aw_save.c AW_SaveSpawn) on the heap, nothing of it resident. --- */
#define IDS_KINDS 3            /* actors, items, spells */
#define IDS_ID_MAX 63
#define WHY_KEPT 0
#define WHY_GONE 1             /* its id is not in this table */
#define WHY_TWICE 2            /* the save names its row twice, or two of its rows have one id */
#define WHY_REFERENCE 3        /* its reference is not in this game, or names another record now */
#define WHY_KEY 4              /* another record of the block has its reference and base */
#define WHY_UNNAMED 5          /* the save's ids do not name its row */
#define LEFT_RECORDS 0
#define LEFT_COUNTS 1
#define LEFT_CHANGES 2
#define LEFT_PICKS 3
typedef struct {uint16_t saved,now;uint32_t at;unsigned char why;} ids_pair_t;   /* AT: the id's row bytes in IDS */
typedef struct {
    unsigned char *ids;int ids_bytes;                 /* the save's block, from its version byte to its last entry */
    ids_pair_t *pair[IDS_KINDS];int n[IDS_KINDS];     /* sorted by the saved row */
    aw_actor_remap_io_t io;
    unsigned long kept[4],left[4];                    /* LEFT_RECORDS .. LEFT_PICKS */
    char names[400];int names_at;unsigned long unnamed;   /* the first ones left out, named (then "and N more") */
} remap_t;
static remap_t *rm;
static void remap_free(void){
    int k;
    if(!rm)return;
    for(k=0;k<IDS_KINDS;k++)free(rm->pair[k]);
    free(rm->ids);free(rm);rm=NULL;
}
static void ids_mark(unsigned char *m,unsigned long bit){m[bit>>3]|=(unsigned char)(1u<<(bit&7));}
static int ids_marked(const unsigned char *m,unsigned long bit){return (m[bit>>3]>>(bit&7))&1;}
/* the folded record id of row ROW of kind K (0 actor, 1 item, 2 spell) into OUT; its length, 0 none */
static int ids_of(int k,int row,char *out,int capacity){
    aw_actor_base_t b;unsigned char e[ASPT_BYTES];int ok;
    out[0]=0;
    if(k==0)ok=AW_ActorBase(row,&b) && string_of((int)b.id,out,capacity);
    else if(k==1)ok=AW_ActorItemId(row,out,capacity);
    else ok=fetch(st->aspt.offset+(uint32_t)row*ASPT_BYTES,e,ASPT_BYTES) && string_of((int)U16(e),out,capacity);
    return ok?(int)strlen(out):0;
}
static int worn_differs(const aw_actor_t *a,unsigned char *slot,uint16_t *item);
int AW_ActorStateIdsExport(unsigned char *out,int capacity,const int *extra,int nextra){
    int na,ni,ns,i,j,k,count[IDS_KINDS]={0,0,0},at=AW_ACTOR_IDS_HEAD;unsigned long base[IDS_KINDS],bits;unsigned char *m;
    if(!st)return 0;
    na=st->nactors;ni=(int)st->aitm.rows;ns=(int)st->aspt.rows;
    base[0]=0;base[1]=(unsigned long)na;base[2]=(unsigned long)na+(unsigned long)ni;bits=base[2]+(unsigned long)ns;
    if(!(m=(unsigned char *)AW_TryMalloc((bits+7)/8)))return -2;   /* a byte per 8 rows, for this write only */
    memset(m,0,(bits+7)/8);
    for(i=0;i<RECORDS();i++){
        const aw_actor_t *a=REC(i);
        if(!KEPT_RECORD(a))continue;
        if(a->base<na)ids_mark(m,a->base);
        for(j=0;j<a->nitems;j++)if(a->items[j].item!=GOLD_ITEM && a->items[j].item<ni)ids_mark(m,base[1]+a->items[j].item);
        for(j=0;j<a->nspells;j++)if(a->spells[j].spell<ns)ids_mark(m,base[2]+a->spells[j].spell);
        if(worn_of(a)){   /* the worn record holds the slots that differ from its start set (put_record) */
            unsigned char slot[SLOTS];uint16_t item[SLOTS];int nw=worn_differs(a,slot,item);
            for(j=0;j<nw;j++)if(item[j]!=NO_ITEM && item[j]!=GOLD_ITEM && item[j]<ni)ids_mark(m,base[1]+item[j]);
        }
    }
    for(i=0;i<na;i++)if(st->dead[i])ids_mark(m,(unsigned long)i);
    if(st->player.flags&AWL_USED)
        for(j=0;j<st->player.nspells;j++)if(st->player.spells[j].spell<ns)ids_mark(m,base[2]+st->player.spells[j].spell);
    for(i=0;extra && i<nextra;i++)if(extra[i]>=0 && extra[i]<na)ids_mark(m,(unsigned long)extra[i]);
    for(k=0;k<IDS_KINDS;k++){
        int rows=k==0?na:k==1?ni:ns;
        for(i=0;i<rows;i++){
            char id[IDS_ID_MAX+1];int len;
            if(!ids_marked(m,base[k]+(unsigned long)i) || !(len=ids_of(k,i,id,sizeof(id))))continue;
            if(at+3+len+8>capacity){free(m);return -1;}
            out[at]=(unsigned char)(i>>8);out[at+1]=(unsigned char)i;out[at+2]=(unsigned char)len;memcpy(out+at+3,id,(size_t)len);
            at+=3+len;count[k]++;
        }
    }
    free(m);
    if(!count[0] && !count[1] && !count[2])return 0;
    out[0]=1;out[1]=0;
    for(k=0;k<IDS_KINDS;k++){out[2+2*k]=(unsigned char)(count[k]>>8);out[3+2*k]=(unsigned char)count[k];}
    out[8]=(unsigned char)(st->file_bytes>>24);out[9]=(unsigned char)(st->file_bytes>>16);
    out[10]=(unsigned char)(st->file_bytes>>8);out[11]=(unsigned char)st->file_bytes;
    out[12]=(unsigned char)(na>>8);out[13]=(unsigned char)na;out[14]=(unsigned char)(ni>>8);out[15]=(unsigned char)ni;
    out[16]=(unsigned char)(ns>>8);out[17]=(unsigned char)ns;
    out[at]=(unsigned char)((uint32_t)at>>24);out[at+1]=(unsigned char)((uint32_t)at>>16);
    out[at+2]=(unsigned char)((uint32_t)at>>8);out[at+3]=(unsigned char)at;memcpy(out+at+4,"AWID",4);
    return at+8;
}
static int ids_walk(const unsigned char *b,int n,int *counts);
int AW_ActorStateIdsBytes(const unsigned char *data,int bytes){
    uint32_t n;int c[IDS_KINDS];
    if(!data || bytes<AW_ACTOR_IDS_HEAD+8 || memcmp(data+bytes-4,"AWID",4))return -1;
    n=u32(data+bytes-8);
    /* the trailer, and entries that fill the block exactly (the last bytes of an older tail are not taken for one) */
    if(n<AW_ACTOR_IDS_HEAD || n>(uint32_t)(bytes-8) || !ids_walk(data+bytes-8-n,(int)n,c))return -1;
    return (int)n+8;
}
/* the entries of the block B (N bytes, the version byte to the last entry) walked: 1 when they fill it exactly */
static int ids_walk(const unsigned char *b,int n,int *counts){
    int k,i,at=AW_ACTOR_IDS_HEAD;
    if(n<AW_ACTOR_IDS_HEAD || b[0]!=1 || b[1])return 0;
    for(k=0;k<IDS_KINDS;k++)counts[k]=(int)U16(b+2+2*k);
    for(k=0;k<IDS_KINDS;k++)for(i=0;i<counts[k];i++){
        if(at+3>n || !b[at+2] || b[at+2]>IDS_ID_MAX || at+3+b[at+2]>n)return 0;
        at+=3+b[at+2];
    }
    return at==n;
}
int AW_ActorStateIdsSame(const unsigned char *data,int bytes){
    const unsigned char *b;int n,c[IDS_KINDS];
    if(!st || (n=AW_ActorStateIdsBytes(data,bytes))<0)return -1;
    b=data+bytes-n;n-=8;
    if(!ids_walk(b,n,c))return -1;
    return u32(b+8)==st->file_bytes && U16(b+12)==(unsigned)st->nactors && U16(b+14)==st->aitm.rows &&
           U16(b+16)==st->aspt.rows;
}
static int pair_by_now(const void *x,const void *y){
    const ids_pair_t *a=(const ids_pair_t *)x,*b=(const ids_pair_t *)y;
    return (int)a->now-(int)b->now;
}
static int pair_by_saved(const void *x,const void *y){
    const ids_pair_t *a=(const ids_pair_t *)x,*b=(const ids_pair_t *)y;
    return (int)a->saved-(int)b->saved;
}
int AW_ActorStateRemapBegin(const unsigned char *data,int bytes,const aw_actor_remap_io_t *io){
    const unsigned char *b;int n,c[IDS_KINDS],k,i,at=AW_ACTOR_IDS_HEAD;
    remap_free();
    if(!st || !io || (n=AW_ActorStateIdsBytes(data,bytes))<0)return 0;
    b=data+bytes-n;n-=8;
    if(!ids_walk(b,n,c) || !(rm=(remap_t *)AW_TryMalloc(sizeof(remap_t))))return 0;
    memset(rm,0,sizeof(*rm));rm->io=*io;
    if(!(rm->ids=(unsigned char *)AW_TryMalloc((unsigned long)n))){remap_free();return 0;}
    memcpy(rm->ids,b,(size_t)n);rm->ids_bytes=n;
    for(k=0;k<IDS_KINDS;k++){
        int rows=k==0?st->nactors:k==1?(int)st->aitm.rows:(int)st->aspt.rows;
        rm->n[k]=c[k];
        if(c[k] && !(rm->pair[k]=(ids_pair_t *)AW_TryMalloc(sizeof(ids_pair_t)*(unsigned long)c[k]))){remap_free();return 0;}
        for(i=0;i<c[k];i++){
            ids_pair_t *p=&rm->pair[k][i];char id[IDS_ID_MAX+1];int len=rm->ids[at+2],now;
            memcpy(id,rm->ids+at+3,(size_t)len);id[len]=0;
            p->saved=(uint16_t)U16(rm->ids+at);p->at=(uint32_t)at;
            /* the actors by the table's own search; the items and spells by the host's (the build's sorted indexes) */
            now=k==0?AW_ActorFind(id):k==1?(io->item_row?io->item_row(io->context,id):-1):
                (io->spell_row?io->spell_row(io->context,id):-1);
            if(now<0 || now>=rows || (k==1 && now==GOLD_ITEM)){p->now=0xFFFF;p->why=WHY_GONE;}
            else{p->now=(uint16_t)now;p->why=WHY_KEPT;}
            at+=3+len;
        }
        /* two saved rows of one id (one row here) and a saved row named twice match nothing */
        if(c[k]>1){
            qsort(rm->pair[k],(size_t)c[k],sizeof(ids_pair_t),pair_by_now);
            for(i=1;i<c[k];i++)if(rm->pair[k][i].why!=WHY_GONE && rm->pair[k][i-1].why!=WHY_GONE &&
                                  rm->pair[k][i].now==rm->pair[k][i-1].now)rm->pair[k][i].why=rm->pair[k][i-1].why=WHY_TWICE;
            qsort(rm->pair[k],(size_t)c[k],sizeof(ids_pair_t),pair_by_saved);
            for(i=1;i<c[k];i++)if(rm->pair[k][i].saved==rm->pair[k][i-1].saved)rm->pair[k][i].why=rm->pair[k][i-1].why=WHY_TWICE;
        }
    }
    return 1;
}
int AW_ActorStateRemapOpen(void){return rm!=NULL;}
int AW_ActorStateRemapIdentity(void){
    int k,i;
    if(!rm || U16(rm->ids+12)!=(unsigned)st->nactors || U16(rm->ids+14)!=st->aitm.rows || U16(rm->ids+16)!=st->aspt.rows)return 0;
    for(k=0;k<IDS_KINDS;k++)for(i=0;i<rm->n[k];i++)
        if(rm->pair[k][i].why!=WHY_KEPT || rm->pair[k][i].now!=rm->pair[k][i].saved)return 0;
    return 1;
}
static const ids_pair_t *remap_find(int k,int saved){
    int lo=0,hi;
    if(!rm || !rm->pair[k])return NULL;
    hi=rm->n[k]-1;
    while(lo<=hi){
        int mid=(lo+hi)/2,s=(int)rm->pair[k][mid].saved;
        if(s==saved)return &rm->pair[k][mid];
        if(s<saved)lo=mid+1;else hi=mid-1;
    }
    return NULL;
}
/* this table's row of the saved row SAVED of kind K, -1 none (*WHY: why); the gold row is the gold row */
static int remap_row(int k,int saved,int *why){
    const ids_pair_t *p;
    if(k==1 && saved==GOLD_ITEM){if(why)*why=WHY_KEPT;return GOLD_ITEM;}
    p=remap_find(k,saved);
    if(why)*why=p?p->why:WHY_UNNAMED;
    return p && p->why==WHY_KEPT?(int)p->now:-1;
}
/* the save's id of the saved row SAVED of kind K into OUT ("" when its ids do not name it) */
static void remap_id(int k,int saved,char *out,int capacity){
    const ids_pair_t *p=remap_find(k,saved);int len;
    out[0]=0;
    if(!p || capacity<2)return;
    len=rm->ids[p->at+2];if(len>capacity-1)len=capacity-1;
    memcpy(out,rm->ids+p->at+3,(size_t)len);out[len]=0;
}
static void put_text(char *line,int size,int *at,const char *s){
    while(*s && *at<size-1)line[(*at)++]=*s++;
    line[*at<size?*at:size-1]=0;
}
static void put_number(char *line,int size,int *at,unsigned long v){
    char d[12];int n=0;
    do{d[n++]=(char)('0'+v%10);v/=10;}while(v && n<11);
    while(n && *at<size-1)line[(*at)++]=d[--n];
    line[*at<size?*at:size-1]=0;
}
static const char *const why_text[]={"kept","no longer in the game data","ambiguous",
                                    "its reference is not in this game or holds another record",
                                    "two records of one reference","not named in the save"};
/* one thing left out: counted under WHAT and named while the line has room (its saved id of kind K, the reference) */
static void remap_left(int what,int k,int saved,uint32_t reference,int why){
    char id[IDS_ID_MAX+1],add[IDS_ID_MAX+96];int n=0;
    rm->left[what]++;
    remap_id(k,saved,id,sizeof(id));
    add[0]=0;
    if(rm->names_at)put_text(add,sizeof(add),&n,", ");
    if(id[0])put_text(add,sizeof(add),&n,id);else{put_text(add,sizeof(add),&n,"row ");put_number(add,sizeof(add),&n,(unsigned long)saved);}
    if(reference){put_text(add,sizeof(add),&n," reference ");put_number(add,sizeof(add),&n,(unsigned long)reference);}
    put_text(add,sizeof(add),&n,what==LEFT_COUNTS?" dead count (":what==LEFT_CHANGES?" change (":what==LEFT_PICKS?" levelled roll (":" (");
    put_text(add,sizeof(add),&n,why_text[why>=0 && why<=WHY_UNNAMED?why:WHY_UNNAMED]);put_text(add,sizeof(add),&n,")");
    if(rm->names_at+n<(int)sizeof(rm->names)-1)put_text(rm->names,(int)sizeof(rm->names),&rm->names_at,add);
    else rm->unnamed++;
}
int AW_ActorStateRemapRow(int saved_row){return rm?remap_row(0,saved_row,NULL):-1;}
int AW_ActorStateRemapPick(int pick){
    int why,now;
    if(!rm || pick<=0)return 0;
    if(pick==1){rm->kept[LEFT_PICKS]++;return 1;}      /* the list rolled nothing: no row of any table */
    if((now=remap_row(0,pick-2,&why))<0){remap_left(LEFT_PICKS,0,pick-2,0,why);return 0;}
    rm->kept[LEFT_PICKS]++;
    return 2+now;
}
unsigned long AW_ActorStateRemapEnd(char *line,int size){
    unsigned long left;int at=0;
    if(line && size>0)line[0]=0;
    if(!rm)return 0;
    left=rm->left[LEFT_RECORDS]+rm->left[LEFT_COUNTS]+rm->left[LEFT_CHANGES];   /* the picks: the list's own count */
    if(line && size>0){
        put_text(line,size,&at,"Actor records matched by reference and record id: ");put_number(line,size,&at,rm->kept[LEFT_RECORDS]);
        put_text(line,size,&at," kept, ");put_number(line,size,&at,rm->left[LEFT_RECORDS]);
        put_text(line,size,&at," left out; dead counts ");put_number(line,size,&at,rm->kept[LEFT_COUNTS]);
        put_text(line,size,&at," kept, ");put_number(line,size,&at,rm->left[LEFT_COUNTS]);
        put_text(line,size,&at," left out; item and spell changes left out ");put_number(line,size,&at,rm->left[LEFT_CHANGES]);
        put_text(line,size,&at,"; levelled rolls ");put_number(line,size,&at,rm->kept[LEFT_PICKS]);
        put_text(line,size,&at," kept, ");put_number(line,size,&at,rm->left[LEFT_PICKS]);put_text(line,size,&at," left out");
        if(rm->names_at){put_text(line,size,&at,"; left out: ");put_text(line,size,&at,rm->names);}
        if(rm->unnamed){put_text(line,size,&at," and ");put_number(line,size,&at,rm->unnamed);put_text(line,size,&at," more");}
        put_text(line,size,&at,".");
    }
    remap_free();
    return left;
}
/* PLAYER-SPELLS-NOT-SAVED-70 (aw_actorstate.h): the player's spell changes in a block of their own */
int AW_ActorPlayerSpellsExport(unsigned char *out,int capacity){
    const aw_actor_t *p;int i,need;
    if(!st || !(st->player.flags&AWL_USED) || !st->player.nspells)return 0;
    p=&st->player;need=8+4*p->nspells;
    if(need>capacity)return -1;
    memcpy(out,"AWPL",4);out[4]=1;out[5]=0;out[6]=(unsigned char)(p->nspells>>8);out[7]=(unsigned char)p->nspells;
    for(i=0;i<p->nspells;i++){
        unsigned char *q=out+8+4*i;
        q[0]=(unsigned char)(p->spells[i].spell>>8);q[1]=(unsigned char)p->spells[i].spell;
        q[2]=(unsigned char)((uint16_t)p->spells[i].change>>8);q[3]=(unsigned char)p->spells[i].change;
    }
    return need;
}
int AW_ActorPlayerSpellsBytes(const unsigned char *data,unsigned long available){
    unsigned long n;
    if(available<8 || memcmp(data,"AWPL",4) || data[4]!=1)return -1;
    n=8+4UL*(((unsigned long)data[6]<<8)|data[7]);
    return n>available?-1:(int)n;
}
int AW_ActorPlayerSpellsImport(const unsigned char *data,int bytes){
    aw_actor_t *p;int i,n;
    if(!st || bytes<8 || AW_ActorPlayerSpellsBytes(data,(unsigned long)bytes)!=bytes)return 0;
    n=(data[6]<<8)|data[7];
    if(n>AW_ACTOR_SPELLS)return 0;
    for(i=0;i<n;i++){   /* every change checked first: a bad one adds nothing (a remapped row: below) */
        int spell=(data[8+4*i]<<8)|data[9+4*i],change=(int16_t)((data[10+4*i]<<8)|data[11+4*i]);
        if((!rm && (uint32_t)spell>=st->aspt.rows) || !saved_change(change))return 0;
    }
    if(!(p=AW_ActorPlayer()))return 0;
    for(i=0;i<n;i++){
        int spell=(data[8+4*i]<<8)|data[9+4*i],change=(int16_t)((data[10+4*i]<<8)|data[11+4*i]),k;void *list;
        /* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76: another table's row read as this table's of the same id */
        if(rm){int why,now=remap_row(2,spell,&why);if(now<0){remap_left(LEFT_CHANGES,2,spell,0,why);continue;}spell=now;}
        for(k=0;k<p->nspells && p->spells[k].spell!=(uint16_t)spell;k++){}
        if(k==p->nspells){
            list=p->spells;
            if(!change_room(&list,p->nspells,&p->spells_capacity))return 0;
            p->spells=(struct aw_actor_spell_s *)list;p->spells[k].spell=(uint16_t)spell;p->nspells++;
        }
        p->spells[k].change=(int16_t)change;
    }
    return 1;
}
int AW_ActorSpellInfo(int spell,int *type,char *name,int capacity,int *cost){
    unsigned char e[4];
    if(name && capacity>0)name[0]=0;
    if(cost)*cost=0;
    if(type)*type=st?spell_type(spell):-1;
    if(!st || spell<0 || (uint32_t)spell>=st->aspc.rows || !fetch(st->aspc.offset+4u*(uint32_t)spell,e,4))return 0;
    if(cost)*cost=(int)U16(e+2);
    if(name && U16(e)!=0xFFFF)string_at((int)U16(e),name,capacity,0);
    return 1;
}
/* DBG-GIVE-SPELL-67: the ASPT rows (every spell of the masters since v0.0.74; before, only those an actor, a script,
 * the starting rule or a trap named) and a row's record id */
int AW_ActorSpellCount(void){return st?(int)st->aspt.rows:0;}
int AW_ActorSpellId(int spell,char *out,int capacity){
    unsigned char e[ASPT_BYTES];
    if(!out || capacity<2)return 0;
    out[0]=0;
    if(!st || spell<0 || (uint32_t)spell>=st->aspt.rows || !fetch(st->aspt.offset+(uint32_t)spell*ASPT_BYTES,e,ASPT_BYTES))return 0;
    return string_at((int)U16(e),out,capacity,0);
}
int AW_ActorSpells(const aw_actor_t *a,int *out,int max){
    aw_actor_base_t b;int i,n=0;unsigned char e[2];
    if(!st || !a)return 0;
    if(a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b))
        for(i=0;i<b.spell_count && n<max;i++){
            if(!fetch(st->aspl.offset+2u*(uint32_t)(b.spell_first+i),e,2))break;
            if(AW_ActorHasSpell(a,(int)U16(e)))out[n++]=(int)U16(e);
        }
    for(i=0;i<a->nspells && n<max;i++)if(a->spells[i].change>0 && !base_spell(a,a->spells[i].spell))out[n++]=a->spells[i].spell;
    return n;
}

/* --- saved games: "AWAS" u8 version (1) u8 0 u16 records, u16 dead counts; then each record and each count,
 * big-endian; a record: u32 reference u16 base u16 flags i16 level i16 attr base/mod [16] i16 skill base/mod [54]
 * f32 dynamic base/current [6] u8 hello fight flee alarm i16 disposition u8 items u8 spells, then (u16 item i16
 * change) per item and (u16 spell i16 change) per spell; a count: u16 base u16 count. The player's record is not
 * here: its sheet is saved with the character.
 * MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68: a version 2 record (the AWAR block only) carries the fight order's target, a
 * u32, between the fixed part and the item changes. A version 1 record's order (its AWL_COMBAT flag) is against the
 * player: the one fight a script could start when those were written.
 * MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): a version 3 record (the AWAR block only, written when a record wears another
 * set than its start set) carries after its spell changes its worn record: u8 slots, then (u8 slot, u16 item, 0xFFFF
 * empty) per slot where it differs from the start set (AW_ActorWornSlots); 0 slots for a record that wears its start
 * set. A record of version 1 or 2 wears its start set.
 * ACTOR-HELLO-CLAMPED-61 (v0.0.76): a version 4 record (the AWAR block only, written when a changed record's Hello is
 * above 255) keeps Hello as a u16 where the u8 stood, so its fixed part is one byte longer (183); a record of version 1
 * to 3 holds Hello in its byte (a save of then had it cut at 255 already), read as it is. AWAS1 records stay version 1
 * (Hello there at most 255). --- */
#define RECORD_FIXED (4+2+2+2+32+108+24+4+2+2)
#define RECORD_HELLO(version) ((version)>=4?1:0)
#define RECORD_BASE(version) (RECORD_FIXED+RECORD_HELLO(version))   /* the fixed part, Hello's second byte with it */
#define RECORD_ORDER(version) ((version)>=2?4:0)
#define RECORD_WORN(version) ((version)>=3?1:0)
#define RECORD_VERSION_MAX 4
/* the slots where A's worn record differs from its start set into SLOT and ITEM (up to SLOTS); their count */
static int worn_differs(const aw_actor_t *a,unsigned char *slot,uint16_t *item){
    const worn_t *w=worn_of(a);uint16_t start[SLOTS];int k,n=0;
    if(!w)return 0;
    start_slots(a,start,0);
    for(k=0;k<SLOTS;k++)if(w->slot[k]!=start[k]){slot[n]=(unsigned char)k;item[n]=w->slot[k];n++;}
    return n;
}
static unsigned char *put16(unsigned char *p,unsigned v){p[0]=(unsigned char)(v>>8);p[1]=(unsigned char)v;return p+2;}
static unsigned char *put32(unsigned char *p,uint32_t v){p[0]=(unsigned char)(v>>24);p[1]=(unsigned char)(v>>16);p[2]=(unsigned char)(v>>8);p[3]=(unsigned char)v;return p+4;}
static unsigned char *putf(unsigned char *p,float f){uint32_t u;memcpy(&u,&f,4);return put32(p,u);}
#define KEPT(a) (((a)->flags&(AWL_USED|AWL_CHANGED))==(AWL_USED|AWL_CHANGED))
static unsigned char *put_record(unsigned char *p,const aw_actor_t *a,int version){
    int j;
    p=put32(p,a->reference);p=put16(p,a->base);p=put16(p,a->flags&(AWL_CHANGED|AWL_DEAD|AWL_DIED|AWL_COMBAT|AWL_BASE_SPELLS|AWL_DIED_ARMED));
    p=put16(p,(unsigned)(uint16_t)a->level);
    for(j=0;j<8;j++){p=put16(p,(unsigned)(uint16_t)a->attr_base[j]);p=put16(p,(unsigned)(uint16_t)a->attr_mod[j]);}
    for(j=0;j<27;j++){p=put16(p,(unsigned)(uint16_t)a->skill_base[j]);p=put16(p,(unsigned)(uint16_t)a->skill_mod[j]);}
    for(j=0;j<3;j++){p=putf(p,a->dyn_base[j]);p=putf(p,a->dyn_cur[j]);}
    if(version>=4)p=put16(p,a->hello);else *p++=(unsigned char)(a->hello>255?255:a->hello);
    *p++=a->fight;*p++=a->flee;*p++=a->alarm;
    p=put16(p,(unsigned)(uint16_t)a->disposition);*p++=a->nitems;*p++=a->nspells;
    if(version>=2)p=put32(p,(a->flags&AWL_COMBAT)?(a->fight_ref?a->fight_ref:AW_ACTOR_PLAYER_REF):0);
    for(j=0;j<a->nitems;j++){p=put16(p,a->items[j].item);p=put16(p,(unsigned)(uint16_t)a->items[j].change);}
    for(j=0;j<a->nspells;j++){p=put16(p,a->spells[j].spell);p=put16(p,(unsigned)(uint16_t)a->spells[j].change);}
    if(version>=3){
        unsigned char slot[SLOTS];uint16_t item[SLOTS];int n=worn_differs(a,slot,item);
        *p++=(unsigned char)n;
        for(j=0;j<n;j++){*p++=slot[j];p=put16(p,item[j]);}
    }
    return p;
}
/* the changed records' count and bytes as records of VERSION */
static int records_need(int *records,int version){
    int i,n=0,need=0;unsigned char slot[SLOTS];uint16_t item[SLOTS];
    for(i=0;i<RECORDS();i++)
        if(KEPT(REC(i))){
            n++;need+=RECORD_BASE(version)+RECORD_ORDER(version)+4*(REC(i)->nitems+REC(i)->nspells);
            if(version>=3)need+=RECORD_WORN(version)+3*worn_differs(REC(i),slot,item);
        }
    *records=n;
    return need;
}
/* the version the changed records need: 4 when a record's Hello is above 255, 3 when a record wears another set than
 * its start set, 2 when a living record's order names another actor, else 1 */
static int records_version(void){
    int i,version=1;
    for(i=0;i<RECORDS();i++){
        const aw_actor_t *a=REC(i);
        if(!KEPT(a))continue;
        if(a->hello>255)return 4;
        if(worn_of(a))version=3;
        else if(version<3 && ORDERED(a) && a->fight_ref && a->fight_ref!=AW_ACTOR_PLAYER_REF)version=2;
    }
    return version;
}
static int export_block(unsigned char *out,int capacity,int with_records){
    int i,records=0,counts=0,need=10;unsigned char *p;
    if(!st)return 0;
    if(with_records)need+=records_need(&records,1);
    if(records>0xFFFF)return -1;                   /* AWAS1 counts in 16 bits: the records go as AWAR */
    for(i=0;i<st->nactors;i++)if(st->dead[i]){counts++;need+=4;}
    if(!records && !counts)return 0;
    if(need>capacity)return -1;
    p=out;memcpy(p,"AWAS",4);p+=4;*p++=1;*p++=0;p=put16(p,(unsigned)records);p=put16(p,(unsigned)counts);
    if(with_records)for(i=0;i<RECORDS();i++)if(KEPT(REC(i)))p=put_record(p,REC(i),1);
    for(i=0;i<st->nactors;i++)if(st->dead[i]){p=put16(p,(unsigned)i);p=put16(p,st->dead[i]);}
    return (int)(p-out);
}
int AW_ActorStateRecordsCopy(void *(*alloc)(unsigned long),unsigned long max,unsigned char **out,int *bytes){
    int need=st?AW_ActorStateExportRecords(NULL,0):0;unsigned char *b;
    *out=NULL;*bytes=0;
    if(need==0)return 1;                 /* nothing changed: nothing to keep, the save goes on */
    if(need<0 || (unsigned long)need>max || !alloc || !(b=(unsigned char *)alloc((unsigned long)need)))return 0;
    if(AW_ActorStateExportRecords(b,need)!=need){free(b);return 0;}
    *out=b;*bytes=need;return 1;
}
int AW_ActorStateExport(unsigned char *out,int capacity){return export_block(out,capacity,1);}
int AW_ActorStateExportCounts(unsigned char *out,int capacity){return export_block(out,capacity,0);}
int AW_ActorStateExportRecords(unsigned char *out,int capacity){
    int i,records,need,version;unsigned char *p;
    if(!st)return 0;
    version=records_version();
    need=12+records_need(&records,version);
    if(!records)return 0;
    if(!out)return need;
    if(need>capacity)return -1;
    p=out;memcpy(p,"AWAR",4);p+=4;*p++=(unsigned char)version;*p++=0;p=put16(p,0);p=put32(p,(uint32_t)records);
    for(i=0;i<RECORDS();i++)if(KEPT(REC(i)))p=put_record(p,REC(i),version);
    return (int)(p-out);
}
/* one record of VERSION from P (END the block's end) into A (released, zero); the bytes read, 0 bad.
 * SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76: with the remap open (rm) every row is the saved table's, read as this table's
 * row of the same id: MODE 1 checks the record (*WHY: kept, or why it cannot be kept: its base id gone or ambiguous, its
 * reference gone or now another record), MODE 2 takes a kept one, its item, spell and worn changes of ids this table
 * lacks left out one by one (counted and named); MODE 0 is the table's own rows (no remap). */
static int get_record(const unsigned char *p,const unsigned char *end,aw_actor_t *a,int version,int mode,int *why){
    const unsigned char *start=p;int j,saved_base;unsigned char ni,ns;uint32_t order=0;
    if(why)*why=WHY_KEPT;
    if(end-p<RECORD_BASE(version)+RECORD_ORDER(version))return 0;
    /* (AWL_WORN is never saved as a flag: the worn record below sets it, v0.0.74) */
    a->reference=u32(p);a->base=(uint16_t)U16(p+4);a->flags=(uint16_t)((U16(p+6)&~AWL_WORN)|AWL_USED|AWL_CHANGED);p+=8;
    saved_base=a->base;
    if(mode){int w,now=remap_row(0,saved_base,&w);a->base=(uint16_t)(now<0?AW_ACTOR_NONE:now);if(now<0 && why)*why=w;}
    else if(a->base>=st->nactors)return 0;
    if(a->reference==AW_ACTOR_PLAYER_REF)return 0;
    a->level=(short)U16(p);p+=2;
    for(j=0;j<8;j++){a->attr_base[j]=(short)U16(p);a->attr_mod[j]=(short)U16(p+2);p+=4;}
    for(j=0;j<27;j++){a->skill_base[j]=(short)U16(p);a->skill_mod[j]=(short)U16(p+2);p+=4;}
    for(j=0;j<3;j++){a->dyn_base[j]=f32(p);a->dyn_cur[j]=f32(p+4);p+=8;
        if(!(a->dyn_base[j]>-1e7f && a->dyn_base[j]<1e7f) || !(a->dyn_cur[j]>-1e7f && a->dyn_cur[j]<1e7f))return 0;}
    if(version>=4){a->hello=(unsigned short)U16(p);p+=2;}else a->hello=*p++;   /* ACTOR-HELLO-CLAMPED-61 */
    a->fight=*p++;a->flee=*p++;a->alarm=*p++;
    a->disposition=(short)U16(p);ni=p[2];ns=p[3];p+=4;
    if(version>=2){order=u32(p);p+=4;}
    if(end-p<4*(ni+ns))return 0;
    for(j=0;j<ni;j++){
        int item=(int)U16(p),change=(int16_t)U16(p+2);p+=4;
        if(mode){int w,now=remap_row(1,item,&w);
            if(!change)return 0;
            if(now<0){if(mode==2)remap_left(LEFT_CHANGES,1,item,0,w);continue;}
            item=now;}
        if(item>=(int)st->aitm.rows || !change || !item_change(a,item,change))return 0;
    }
    for(j=0;j<ns;j++){
        int spell=(int)U16(p),change=(int16_t)U16(p+2);void *list=a->spells;
        p+=4;
        if(mode){int w,now=remap_row(2,spell,&w);
            if(!saved_change(change))return 0;
            if(now<0){if(mode==2)remap_left(LEFT_CHANGES,2,spell,0,w);continue;}
            spell=now;}
        if(spell>=(int)st->aspt.rows || !saved_change(change) ||
           !change_room(&list,a->nspells,&a->spells_capacity))return 0;
        a->spells=(struct aw_actor_spell_s *)list;
        a->spells[a->nspells].spell=(uint16_t)spell;a->spells[a->nspells].change=(int16_t)change;a->nspells++;
    }
    if(version>=3){   /* its worn record: the start set with the slots that differ */
        uint16_t slots[SLOTS];int n;
        if(end-p<1 || (n=*p++)>SLOTS || end-p<3*n)return 0;
        start_slots(a,slots,0);
        for(j=0;j<n;j++,p+=3){
            unsigned item=U16(p+1);
            if(p[0]>=SLOTS)return 0;
            /* another table's worn item: this table's of the same id, an empty slot when it has none */
            if(mode && item!=NO_ITEM){int w,now=remap_row(1,(int)item,&w);
                if(now<0){if(mode==2)remap_left(LEFT_CHANGES,1,(int)item,0,w);item=NO_ITEM;}else item=(unsigned)now;}
            if(item!=NO_ITEM && item>=st->aitm.rows)return 0;
            slots[p[0]]=(uint16_t)item;
        }
        if(n && !worn_set(a,slots))return 0;
    }
    /* the reference: in this game and still that record (the host's identity table; OpenMW: the same RefNum AND the
     * same RefId, else the state is dropped), checked once, with the record */
    if(mode==1 && why && *why==WHY_KEPT && rm->io.reference_ok){
        char id[IDS_ID_MAX+1];remap_id(0,saved_base,id,sizeof(id));
        if(!rm->io.reference_ok(rm->io.context,a->reference,id))*why=WHY_REFERENCE;
    }
    a->flags=(uint16_t)(a->flags|AWL_USED|AWL_CHANGED);   /* item_change marked it changed too */
    /* the order: a dead record holds none; a version 1 order, or a version 2 one without a target, is the player's */
    if(a->flags&AWL_DEAD)a->flags&=~AWL_COMBAT;
    a->fight_ref=!(a->flags&AWL_COMBAT)?0:(order && order!=a->reference)?order:AW_ACTOR_PLAYER_REF;
    {aw_actor_base_t b;if(AW_ActorBase(a->base,&b)){a->kind=b.kind;a->record_flags=b.flags;}}
    return (int)(p-start);
}
static const unsigned char *skip_records(const unsigned char *p,const unsigned char *end,int records,int version);
/* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76: a record's stable key (its reference and this table's base) and its place */
typedef struct {uint32_t reference;uint16_t base;int index;} record_key_t;
static int key_order(const void *x,const void *y){
    const record_key_t *a=(const record_key_t *)x,*b=(const record_key_t *)y;
    if(a->reference!=b->reference)return a->reference<b->reference?-1:1;
    return (int)a->base-(int)b->base;
}
/* RECORDS records of VERSION from P to END into the pool, every one checked first, so a bad block adds nothing; 1
 * good, 0 bad. With the remap open each is read against the saved table's ids (get_record MODE 1): the ones that cannot
 * be kept, and every record whose reference and base another record of the block has too (which of them is meant
 * cannot be told), are left out and named; the rest come in as this table's rows (MODE 2). */
static int import_records(const unsigned char *p,const unsigned char *end,int records,int version){
    int i,n,mode=rm?1:0;unsigned char *why=NULL;record_key_t *key=NULL;
    if(records>AW_ACTOR_POOL_MAX)return 0;
    if(mode && records>0){
        why=(unsigned char *)AW_TryMalloc((unsigned long)records);
        key=(record_key_t *)AW_TryMalloc(sizeof(record_key_t)*(unsigned long)records);
        if(!why || !key){free(why);free(key);return 0;}
    }
    {   aw_actor_t check;const unsigned char *r=p;int w;
        for(i=0;i<records;i++){
            memset(&check,0,sizeof(check));
            n=get_record(r,end,&check,version,mode,&w);
            if(why){why[i]=(unsigned char)w;key[i].reference=check.reference;key[i].base=check.base;key[i].index=i;}
            release(&check);
            if(!n){free(why);free(key);return 0;}
            r+=n;
        }
    }
    if(why && records>1){
        int j,k;
        qsort(key,(size_t)records,sizeof(record_key_t),key_order);
        for(i=0;i<records;i=j){
            for(j=i+1;j<records && !key_order(&key[i],&key[j]);j++){}
            if(j-i>1)for(k=i;k<j;k++)if(why[key[k].index]==WHY_KEPT)why[key[k].index]=WHY_KEY;
        }
    }
    pool_generation++;
    for(i=0;i<records;i++){
        aw_actor_t *a;
        if(why && why[i]!=WHY_KEPT){
            remap_left(LEFT_RECORDS,0,(int)U16(p+4),u32(p),why[i]);
            p=skip_records(p,end,1,version);
            continue;
        }
        if(!(a=import_slot(end-p>=4?u32(p):0))){free(why);free(key);return 0;}
        memset(a,0,sizeof(*a));
        if(!(n=get_record(p,end,a,version,mode?2:0,NULL))){release(a);memset(a,0,sizeof(*a));free(why);free(key);return 0;}
        p+=n;
        if(mode)rm->kept[LEFT_RECORDS]++;
    }
    free(why);free(key);
    return 1;
}
static const unsigned char *skip_records(const unsigned char *p,const unsigned char *end,int records,int version){
    int i,base=RECORD_BASE(version),fixed=base+RECORD_ORDER(version);
    for(i=0;i<records;i++){
        if(end-p<fixed)return NULL;
        {int extra=4*(p[base-2]+p[base-1]);if(end-p<fixed+extra)return NULL;p+=fixed+extra;}
        if(version>=3){if(end-p<1 || end-p<1+3*p[0])return NULL;p+=1+3*p[0];}
    }
    return p;
}
int AW_ActorStateImport(const unsigned char *data,int bytes){
    const unsigned char *p=data,*end=data+bytes,*q;int i,records,counts;
    if(!st)return 0;
    pool_empty();
    memset(st->dead,0,sizeof(uint16_t)*(unsigned long)st->nactors);
    if(!data || !bytes)return 1;                  /* a save without actor changes */
    if(bytes<10 || memcmp(p,"AWAS",4) || p[4]!=1)return 0;
    records=(int)U16(p+6);counts=(int)U16(p+8);p+=10;
    /* an older save's records (at most 128 then) are taken into the pool as they are: migrated */
    if(!(q=skip_records(p,end,records,1)) || !import_records(p,q,records,1))goto bad;
    p=q;
    for(i=0;i<counts;i++){
        int row;
        if(end-p<4)goto bad;
        row=(int)U16(p);
        /* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76: another table's row, as this table's of the same record id (OpenMW
         * keeps the death counts by record id, mwmechanics/actors.cpp readRecord, an id the data lacks left out) */
        if(rm){int why,now=remap_row(0,row,&why);
            if(now<0)remap_left(LEFT_COUNTS,0,row,0,why);else{st->dead[now]=(uint16_t)U16(p+2);rm->kept[LEFT_COUNTS]++;}
            p+=4;continue;}
        if(row>=st->nactors)goto bad;
        st->dead[row]=(uint16_t)U16(p+2);p+=4;
    }
    if(p!=end)goto bad;
    return 1;
bad:
    pool_empty();memset(st->dead,0,sizeof(uint16_t)*(unsigned long)st->nactors);
    return 0;
}
int AW_ActorStateImportRecords(const unsigned char *data,int bytes){
    const unsigned char *p=data,*end=data+bytes,*q;int records,version;
    if(!st)return 0;
    if(!data || !bytes)return 1;
    if(bytes<12 || memcmp(p,"AWAR",4) || p[4]<1 || p[4]>RECORD_VERSION_MAX || p[5] || U16(p+6))return 0;
    version=p[4];records=(int)u32(p+8);p+=12;
    if(records<1 || records>AW_ACTOR_POOL_MAX || !(q=skip_records(p,end,records,version)) || q!=end)return 0;
    return import_records(p,q,records,version);   /* every record checked first there, so a bad block adds nothing */
}
/* The items A holds now (its base list and the changes, gold not counted: it is the record's gold), with counts and
 * whether equipped; up to MAX; the count of distinct items. For a merchant's stock (the dialogue's Barter). */
/* ITEM's count in A from its base list's run E (ENTRIES rows, read once) and its changes, as AW_ActorItemCount gives it
 * (gold is not asked here); *EQUIPPED 1 when a worn or held row of the run names it */
static int run_count(const aw_actor_t *a,const unsigned char *e,int entries,int item,int *equipped){
    int i,n=0;
    *equipped=0;
    for(i=0;i<entries;i++,e+=AINV_BYTES)
        if((int)U16(e)==item){n+=(int16_t)U16(e+2);if(e[4]&AWI_INV_EQUIPPED)*equipped=1;}
    for(i=0;i<a->nitems;i++)if(a->items[i].item==item)n+=a->items[i].change;
    return n<0?0:n;
}
/* the same, a read per row and per count (no room for the run) */
static int items_by_row(const aw_actor_t *a,const aw_actor_base_t *b,int *items,int *counts,int *equipped,int max){
    int i,j,n=0,seen;unsigned char e[AINV_BYTES];
    for(i=0;i<b->inv_count && n<max;i++){
        int item;
        if(!fetch(st->ainv.offset+(uint32_t)(b->inv_first+i)*AINV_BYTES,e,AINV_BYTES))break;
        item=(int)U16(e);seen=0;
        if(item==GOLD_ITEM)continue;
        for(j=0;j<n;j++)if(items[j]==item)seen=1;
        if(seen || AW_ActorItemCount(a,item)<=0)continue;
        items[n]=item;counts[n]=AW_ActorItemCount(a,item);base_count(a,item,&equipped[n]);n++;
    }
    for(i=0;i<a->nitems && n<max;i++){
        int item=a->items[i].item;seen=0;
        if(item==GOLD_ITEM)continue;
        for(j=0;j<n;j++)if(items[j]==item)seen=1;
        if(seen || AW_ActorItemCount(a,item)<=0)continue;
        items[n]=item;counts[n]=AW_ActorItemCount(a,item);equipped[n]=0;n++;
    }
    return n;
}
int AW_ActorItems(const aw_actor_t *a,int *items,int *counts,int *equipped,int max){
    aw_actor_base_t b;int i,j,n=0,seen,entries=0,count,worn;unsigned char *run=NULL;
    if(!st || !a)return 0;
    /* BODY-SEARCH-NOT-ACTOR-RECORD-70: the base list read in one piece (a body's search and a share list it on every
     * fill; one read of each row per item and count before: about 3 x the rows squared reads, 5,000 for a merchant
     * with 40 rows) */
    if(a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b) && b.inv_count>0){
        if(!(run=(unsigned char *)AW_TryMalloc((unsigned long)b.inv_count*AINV_BYTES))){
            n=items_by_row(a,&b,items,counts,equipped,max);
            worn_marks(a,items,counts,equipped,n);
            bound_marks(a,items,equipped,n);   /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74) */
            return n;
        }
        if(fetch(st->ainv.offset+(uint32_t)b.inv_first*AINV_BYTES,run,(uint32_t)b.inv_count*AINV_BYTES))entries=b.inv_count;
    }
    for(i=0;i<entries && n<max;i++){
        int item=(int)U16(run+i*AINV_BYTES);seen=0;
        if(item==GOLD_ITEM)continue;
        for(j=0;j<n;j++)if(items[j]==item)seen=1;
        if(seen || (count=run_count(a,run,entries,item,&worn))<=0)continue;
        items[n]=item;counts[n]=count;equipped[n]=worn;n++;
    }
    for(i=0;i<a->nitems && n<max;i++){
        int item=a->items[i].item;seen=0;
        if(item==GOLD_ITEM)continue;
        for(j=0;j<n;j++)if(items[j]==item)seen=1;
        if(seen || (count=run_count(a,run,entries,item,&worn))<=0)continue;
        items[n]=item;counts[n]=count;equipped[n]=0;n++;
    }
    free(run);
    worn_marks(a,items,counts,equipped,n);
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): a carried bound item is worn, what its slot held is not */
    bound_marks(a,items,equipped,n);
    return n;
}
/* The id of item ITEM (AITM), folded; 0 when there is none */
int AW_ActorItemId(int item,char *out,int capacity){
    aw_item_t it;
    if(capacity>0)out[0]=0;
    return AW_ActorItem(item,&it) && string_of((int)it.id,out,capacity);
}
/* NPC-PARTS-RUNTIME-59 (v0.0.72): two ids alike, any case, a space and the recipes' '|' the same */
static int taken_char(int c){return c=='|'?' ':c>='A' && c<='Z'?c-'A'+'a':c;}
static int taken_same(const char *a,const char *b){
    for(;*a && *b;a++,b++)if(taken_char((unsigned char)*a)!=taken_char((unsigned char)*b))return 0;
    return !*a && !*b;
}
int AW_ActorItemsTaken(const aw_actor_t *a,const char *const *ids,int n,unsigned long *gone){
    int i,j,k=0;char id[64];
    if(gone)*gone=0;
    if(!st || !a)return 0;
    if(n>32)n=32;
    for(i=0;i<a->nitems;i++){
        if(a->items[i].change>=0 || AW_ActorItemCount(a,a->items[i].item)>0)continue;
        if(!ids)return 1;
        if(!AW_ActorItemId(a->items[i].item,id,(int)sizeof(id)))continue;
        for(j=0;j<n;j++)
            if(ids[j] && taken_same(ids[j],id) && !(gone && (*gone>>j&1))){if(gone)*gone|=1ul<<j;k++;}
    }
    return k;
}
int AW_ActorString(int index,char *out,int capacity){
    if(capacity>0)out[0]=0;
    return st && capacity>1 && index!=AW_ACTOR_NONE && string_at(index,out,capacity,0);
}
/* --- things sold to merchants that did not stock them (BARTER-SOLD-ITEM-LOST-58) ---
 * They go into that merchant's stock and can be bought back, as in the original (OpenMW moves them into its
 * container). Allocated only once such a thing is sold (nothing kept before), carried in the saved game (AWSL). */
typedef struct {uint32_t reference;char id[40];int16_t count;} sold_t;
/* bounded: a playthrough never sells this many kinds to merchants that do not stock them; past it the oldest entry
 * goes (that merchant forgets it, as a restock would) */
#define AW_SOLD_MAX 1024
#define AW_SOLD_ENTRY 48            /* sizeof(sold_t), at most (46 on the 68k, 48 where uint32_t aligns to 4) */
AW_RESIDENT_GROWS("barter sold things (BARTER-SOLD-ITEM-LOST-58)",AW_SOLD_MAX,AW_SOLD_ENTRY);
typedef char aw_sold_entry_fits[sizeof(sold_t)<=AW_SOLD_ENTRY?1:-1];
static sold_t *sold;static int sold_count,sold_capacity;
static void sold_remove(int i){
    if(i<0 || i>=sold_count)return;
    memmove(sold+i,sold+i+1,sizeof(sold_t)*(size_t)(sold_count-i-1));sold_count--;   /* the order stays by age */
}
static int ci_equal(const char *a,const char *b){while(*a && fold(*a)==fold(*b)){a++;b++;}return !*a && !*b;}
void AW_SoldReset(void){free(sold);sold=NULL;sold_count=sold_capacity=0;}
int AW_SoldCount(void){return sold_count;}
int AW_SoldMax(void){return AW_SOLD_MAX;}
int AW_SoldAt(int i,uint32_t *reference,char *id,int capacity,int *count){
    if(i<0 || i>=sold_count || capacity<1)return 0;
    *reference=sold[i].reference;*count=sold[i].count;
    strncpy(id,sold[i].id,(size_t)capacity-1);id[capacity-1]=0;
    return 1;
}
int AW_SoldAdd(uint32_t reference,const char *id,int delta){
    int i;
    if(!id || !*id || strlen(id)>=sizeof(sold[0].id))return 0;
    for(i=0;i<sold_count;i++)if(sold[i].reference==reference && ci_equal(sold[i].id,id))break;
    if(i==sold_count){
        if(delta<=0)return 0;
        if(sold_count==AW_SOLD_MAX){sold_remove(0);i=sold_count;}   /* the oldest is forgotten */
        if(sold_count==sold_capacity){
            int grow=sold_capacity?sold_capacity*2:16;sold_t *n;
            if(grow>AW_SOLD_MAX)grow=AW_SOLD_MAX;
            n=(sold_t *)AW_TryMalloc(sizeof(sold_t)*(unsigned long)grow);
            if(!n)return 0;
            if(sold)memcpy(n,sold,sizeof(sold_t)*(size_t)sold_count);
            free(sold);sold=n;sold_capacity=grow;
        }
        sold[i].reference=reference;strcpy(sold[i].id,id);sold[i].count=0;sold_count++;
    }
    if(sold[i].count+delta<0 || sold[i].count+delta>32767)return 0;
    sold[i].count=(int16_t)(sold[i].count+delta);
    if(!sold[i].count)sold_remove(i);
    return 1;
}
int AW_SoldForget(uint32_t reference){
    int i=0,n=0;
    while(i<sold_count){if(sold[i].reference==reference){sold_remove(i);n++;}else i++;}
    return n;
}
/* "AWSL" u16 rows, then per row: u32 reference, u8 id length, the id, i16 count. The bytes written, -1 no room. */
int AW_SoldExport(unsigned char *out,int capacity){
    int k,need=6;unsigned char *q=out;
    for(k=0;k<sold_count;k++)need+=7+(int)strlen(sold[k].id);
    if(need>capacity)return -1;
    memcpy(q,"AWSL",4);q[4]=(unsigned char)(sold_count>>8);q[5]=(unsigned char)sold_count;q+=6;
    for(k=0;k<sold_count;k++){
        int len=(int)strlen(sold[k].id);uint16_t c=(uint16_t)sold[k].count;
        q[0]=(unsigned char)(sold[k].reference>>24);q[1]=(unsigned char)(sold[k].reference>>16);
        q[2]=(unsigned char)(sold[k].reference>>8);q[3]=(unsigned char)sold[k].reference;
        q[4]=(unsigned char)len;memcpy(q+5,sold[k].id,(size_t)len);q[5+len]=(unsigned char)(c>>8);q[6+len]=(unsigned char)c;
        q+=7+len;
    }
    return need;
}
/* The block written above, replacing what is kept; the bytes read, -1 unreadable (then none kept). */
int AW_SoldImport(const unsigned char *p,int bytes){
    int rows,k,at=6;char id[40];
    AW_SoldReset();
    if(!p || bytes<6 || memcmp(p,"AWSL",4))return -1;
    rows=(p[4]<<8)|p[5];
    for(k=0;k<rows;k++){
        int len;uint32_t ref;int16_t count;
        if(at+5>bytes || (len=p[at+4])>=(int)sizeof(id) || at+7+len>bytes){AW_SoldReset();return -1;}
        ref=((uint32_t)p[at]<<24)|((uint32_t)p[at+1]<<16)|((uint32_t)p[at+2]<<8)|p[at+3];
        memcpy(id,p+at+5,(size_t)len);id[len]=0;count=(int16_t)((p[at+5+len]<<8)|p[at+6+len]);
        if(count>0 && !AW_SoldAdd(ref,id,count)){AW_SoldReset();return -1;}
        at+=7+len;
    }
    return at;
}
/* --- the merchants' gold (TRANSACTIONS-AS-ORIGINAL-75; aw_actorstate.h AW_GoldPool*) --- sorted by reference, allocated
 * only once a merchant's gold first differs from its record's, carried in the saved game (AWGP) */
typedef struct {uint32_t reference;int32_t gold,restocked;} goldpool_t;
AW_RESIDENT_GROWS("merchants' gold (TRANSACTIONS-AS-ORIGINAL-75)",AW_GOLDPOOL_MAX,AW_GOLDPOOL_BYTES);
typedef char aw_goldpool_entry_fits[sizeof(goldpool_t)<=AW_GOLDPOOL_BYTES?1:-1];
static goldpool_t *pools;static int pool_count,pool_capacity;
void AW_GoldPoolReset(void){free(pools);pools=NULL;pool_count=pool_capacity=0;}
int AW_GoldPoolCount(void){return pool_count;}
static int pool_from(uint32_t reference){
    int lo=0,hi=pool_count;
    while(lo<hi){int mid=(lo+hi)/2;if(pools[mid].reference<reference)lo=mid+1;else hi=mid;}
    return lo;
}
static int pool_at(uint32_t reference){int at=pool_from(reference);return at<pool_count && pools[at].reference==reference?at:-1;}
static void pool_drop(int i){
    if(i<0 || i>=pool_count)return;
    memmove(pools+i,pools+i+1,sizeof(goldpool_t)*(size_t)(pool_count-i-1));pool_count--;
}
#define POOL_RECORDS (-1)   /* a row's gold: the record's own (restocked; only the minute of it is kept) */
/* a row for REFERENCE (made holding the record's gold, OPENED as its restock, when it has none); -1 no memory. A full
 * table lets a row go: one that holds its record's gold (nothing lost but the minute of its next restock) before one
 * that does not, the one restocked longest ago among them. */
static int pool_row(uint32_t reference,long opened){
    int at=pool_at(reference),i,oldest=-1;
    if(at>=0)return at;
    if(pool_count>=AW_GOLDPOOL_MAX){
        for(i=0;i<pool_count;i++){
            int own=pools[i].gold==POOL_RECORDS,best=oldest>=0 && pools[oldest].gold==POOL_RECORDS;
            if(oldest<0 || own>best || (own==best && pools[i].restocked<pools[oldest].restocked))oldest=i;
        }
        pool_drop(oldest);
    }
    if(pool_count==pool_capacity){
        int grow=pool_capacity?pool_capacity*2:16;goldpool_t *n;
        if(grow>AW_GOLDPOOL_MAX)grow=AW_GOLDPOOL_MAX;
        if(!(n=(goldpool_t *)AW_TryMalloc(sizeof(goldpool_t)*(unsigned long)grow)))return -1;
        if(pools)memcpy(n,pools,sizeof(goldpool_t)*(size_t)pool_count);
        free(pools);pools=n;pool_capacity=grow;
    }
    at=pool_from(reference);
    memmove(pools+at+1,pools+at,sizeof(goldpool_t)*(size_t)(pool_count-at));pool_count++;
    pools[at].reference=reference;pools[at].gold=POOL_RECORDS;pools[at].restocked=(int32_t)opened;
    return at;
}
static int pool_gold(int at,int base){return at<0 || pools[at].gold==POOL_RECORDS?(base>0?base:0):pools[at].gold;}
int AW_GoldPoolRestock(uint32_t reference,int base,long now,long delay,int keep){
    int at=pool_at(reference);
    if(!reference)return base>0?base:0;
    /* no row: restocked long ago (OpenMW's first restock time is the start), so it restocks now */
    if(at<0){if(keep)(void)pool_row(reference,now);return base>0?base:0;}
    if(now-delay>=(long)pools[at].restocked){   /* a difference: no sum past the i32 range */
        if(!keep){pool_drop(at);return base>0?base:0;}
        pools[at].gold=POOL_RECORDS;pools[at].restocked=(int32_t)now;
    }
    return pool_gold(at,base);
}
int AW_GoldPool(uint32_t reference,int base){return pool_gold(reference?pool_at(reference):-1,base);}
int AW_GoldPoolAdd(uint32_t reference,int base,int delta,long opened){
    int at,gold;
    if(!delta)return 1;
    if(delta<-0x7FFFFFFF || (delta<0 && AW_GoldPool(reference,base)<-delta))return 0;   /* sBarterDialog2: it cannot pay */
    if(!reference)return 1;   /* no reference to keep it by (a script-less stand-in): the record's gold each time */
    if((at=pool_row(reference,opened))<0)return 0;
    gold=pool_gold(at,base);
    pools[at].gold=delta>0 && gold>0x7FFFFFFF-delta?0x7FFFFFFF:gold+delta;
    return 1;
}
int AW_GoldPoolForget(uint32_t reference){int at=pool_at(reference);if(at<0)return 0;pool_drop(at);return 1;}
int AW_GoldPoolExport(unsigned char *out,int capacity){
    int i,at=6;
    if(!pool_count)return 0;
    if(6+AW_GOLDPOOL_BYTES*pool_count>capacity)return -1;
    memcpy(out,"AWGP",4);out[4]=(unsigned char)(pool_count>>8);out[5]=(unsigned char)pool_count;
    for(i=0;i<pool_count;i++,at+=AW_GOLDPOOL_BYTES){
        const goldpool_t *g=&pools[i];
        out[at]=(unsigned char)(g->reference>>24);out[at+1]=(unsigned char)(g->reference>>16);
        out[at+2]=(unsigned char)(g->reference>>8);out[at+3]=(unsigned char)g->reference;
        out[at+4]=(unsigned char)((uint32_t)g->gold>>24);out[at+5]=(unsigned char)((uint32_t)g->gold>>16);
        out[at+6]=(unsigned char)((uint32_t)g->gold>>8);out[at+7]=(unsigned char)g->gold;
        out[at+8]=(unsigned char)((uint32_t)g->restocked>>24);out[at+9]=(unsigned char)((uint32_t)g->restocked>>16);
        out[at+10]=(unsigned char)((uint32_t)g->restocked>>8);out[at+11]=(unsigned char)g->restocked;
    }
    return at;
}
/* every value a row can hold is read back (SAVE-REFUSED-VALUE-RANGE-NIBANI-75): the gold -1 (the record's) ..
 * 0x7FFFFFFF, the minute any i32; refused only a row the writer never makes (reference 0, gold below -1, out of
 * order, past the bound) */
int AW_GoldPoolImport(const unsigned char *p,int bytes){
    int i,n;
    AW_GoldPoolReset();
    if(!p || bytes<6 || memcmp(p,"AWGP",4))return -1;
    n=(int)U16(p+4);
    if(n<1 || n>AW_GOLDPOOL_MAX || 6+AW_GOLDPOOL_BYTES*n>bytes)return -1;
    if(!(pools=(goldpool_t *)AW_TryMalloc(sizeof(goldpool_t)*(unsigned long)n)))return -1;
    pool_capacity=n;
    for(i=0;i<n;i++){
        const unsigned char *q=p+6+AW_GOLDPOOL_BYTES*i;goldpool_t g;
        g.reference=u32(q);g.gold=(int32_t)u32(q+4);g.restocked=(int32_t)u32(q+8);
        if(!g.reference || g.gold<POOL_RECORDS || (i && g.reference<=pools[i-1].reference)){AW_GoldPoolReset();return -1;}
        pools[i]=g;pool_count=i+1;
    }
    return 6+AW_GOLDPOOL_BYTES*n;
}
/* --- Companion Share (DIALOGUE-COMPANION-SHARE-MISSING-68, v0.0.70; aw_actorstate.h) --- */
/* the gold A carries beyond its record's barter pool (OpenMW keeps the pool apart from the inventory: npc.cpp 376,
 * creature.cpp 166 setGoldPool), never below 0 */
static int share_gold(const aw_actor_t *a){
    aw_actor_base_t b;int pool=0,n=AW_ActorItemCount(a,GOLD_ITEM);
    if(a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b))pool=(int)(b.gold>32767?32767:b.gold);
    return n>pool?n-pool:0;
}
/* a row of things that can be held (not a levelled list, not a name no record has) */
static int share_holdable(int item){aw_item_t it;return AW_ActorItem(item,&it) && it.kind!=AWK_LEVELLED && it.kind!=AWK_UNKNOWN;}
int AW_ActorShareItems(const aw_actor_t *a,uint32_t reference,aw_share_item_t *out,int max){
    static int items[AW_SHARE_MAX],counts[AW_SHARE_MAX],equipped[AW_SHARE_MAX];   /* static: the 68k stack is small */
    int n,i,k=0,gold;
    if(!st || !a || !out || max<1)return 0;
    if(max>AW_SHARE_MAX)max=AW_SHARE_MAX;
    n=AW_ActorItems(a,items,counts,equipped,max);
    for(i=0;i<n && k<max;i++){
        if(!share_holdable(items[i]) || !AW_ActorItemId(items[i],out[k].id,(int)sizeof(out[k].id)))continue;
        out[k].count=counts[i];out[k].row=items[i];out[k].equipped=equipped[i];k++;
    }
    if(k<max && (gold=share_gold(a))>0 && AW_ActorItemId(GOLD_ITEM,out[k].id,(int)sizeof(out[k].id))){
        out[k].count=gold;out[k].row=GOLD_ITEM;out[k].equipped=0;k++;
    }
    for(i=0;i<sold_count && k<max;i++)   /* the kept list's ids fit (sold_t id[40], AW_SoldAdd) */
        if(sold[i].reference==reference && sold[i].count>0){
            memcpy(out[k].id,sold[i].id,sizeof(out[k].id));out[k].id[sizeof(out[k].id)-1]=0;
            out[k].count=sold[i].count;out[k].row=AW_SHARE_KEPT;out[k].equipped=0;k++;
        }
    return k;
}
static int share_own_row(const aw_actor_t *a,const char *id);
/* the entry of ID among A's things now (as AW_ActorShareItems lists it: the gold beyond the pool, a row of its record
 * that names it with a count, else the kept list), 0 found, -1 none; no list is made for it */
static int share_find(const aw_actor_t *a,uint32_t reference,const char *id,aw_share_item_t *one){
    char gold[40];int row,i;
    memset(one,0,sizeof(*one));
    if(AW_ActorItemId(GOLD_ITEM,gold,(int)sizeof(gold)) && ci_equal(gold,id)){
        one->row=GOLD_ITEM;one->count=share_gold(a);return one->count>0?0:-1;}
    if((row=share_own_row(a,id))>=0 && (one->count=AW_ActorItemCount(a,row))>0){one->row=row;return 0;}
    for(i=0;i<sold_count;i++)
        if(sold[i].reference==reference && sold[i].count>0 && ci_equal(sold[i].id,id)){
            memcpy(one->id,sold[i].id,sizeof(one->id));one->id[sizeof(one->id)-1]=0;
            one->row=AW_SHARE_KEPT;one->count=sold[i].count;return 0;}
    return -1;
}
int AW_ActorShareCount(const aw_actor_t *a,uint32_t reference,const char *id){
    aw_share_item_t one;
    return st && a && id && share_find(a,reference,id,&one)>=0?one.count:0;
}
int AW_ActorShareTake(aw_actor_t *a,uint32_t reference,const char *id,int count){
    aw_share_item_t one;
    if(!st || !a || !id || count<1 || share_find(a,reference,id,&one)<0)return 0;
    if(count>one.count)count=one.count;     /* gold: never the record's barter pool (share_gold) */
    if(one.row==AW_SHARE_KEPT)return AW_SoldAdd(reference,one.id,-count)?count:0;   /* its own spelling there */
    return AW_ActorRemoveSpare(a,one.row,count);   /* the player's pick: a spare copy before a worn one (v0.0.74) */
}
/* the row of A's record that names ID (its base list, whatever it holds now, and its changes), -1 none */
static int share_own_row(const aw_actor_t *a,const char *id){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];char got[40];int i;
    if(a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b))for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))break;
        if(share_holdable((int)U16(e)) && AW_ActorItemId((int)U16(e),got,(int)sizeof(got)) && ci_equal(got,id))return (int)U16(e);
    }
    for(i=0;i<a->nitems;i++)
        if(share_holdable(a->items[i].item) && AW_ActorItemId(a->items[i].item,got,(int)sizeof(got)) && ci_equal(got,id))
            return a->items[i].item;
    return -1;
}
int AW_ActorShareGive(aw_actor_t *a,uint32_t reference,const char *id,int count){
    char gold[40];int row;
    if(!st || !a || !id || !*id || count<1 || count>32767)return 0;
    row=AW_ActorItemId(GOLD_ITEM,gold,(int)sizeof(gold)) && ci_equal(gold,id)?GOLD_ITEM:share_own_row(a,id);
    if(row>=0 && AW_ActorAddItem(a,row,count))return count;
    return AW_SoldAdd(reference,id,count)?count:0;   /* no row of its record names it (or its change list is full) */
}
/* BODY-SEARCH-NOT-ACTOR-RECORD-70 (aw_actorstate.h): an old save's body changes onto the record */
int AW_ActorBodyMerge(aw_actor_t *a,uint32_t reference,const aw_share_item_t *changes,int n,int rolled){
    aw_actor_base_t b;unsigned char e[AINV_BYTES];int i,count,made=0;
    if(!st || !a)return 0;
    /* the rolls the body kept stand for the picks of the same levelled entries the record was made with */
    if(rolled && a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b))for(i=0;i<b.inv_count;i++){
        if(!fetch(st->ainv.offset+(uint32_t)(b.inv_first+i)*AINV_BYTES,e,AINV_BYTES))break;
        if((e[4]&AWI_INV_LEVELLED) && (count=(int16_t)U16(e+2))>0)AW_ActorRemoveItem(a,(int)U16(e),count);
    }
    /* what went in first, then what was taken (a take never stops at a count a put would have raised) */
    for(i=0;changes && i<n;i++)if(changes[i].count>0 && AW_ActorShareGive(a,reference,changes[i].id,changes[i].count))made++;
    for(i=0;changes && i<n;i++)if(changes[i].count<0 && AW_ActorShareTake(a,reference,changes[i].id,-changes[i].count))made++;
    if(rolled || made)AW_ActorMarkChanged(a);
    return made;
}
/* --- magic effects and spell effects (Spellmaking, Enchanting): read only while a window or a cast needs them --- */
int AW_ActorMagicEffect(int index,aw_mgef_t *out){
    unsigned char e[12];uint32_t flags,bits;
    if(!st || index<0 || (uint32_t)index>=st->amge.rows || !fetch(st->amge.offset+12u*(uint32_t)index,e,12) || !e[9])return 0;
    flags=u32(e);bits=u32(e+4);
    memcpy(&out->base_cost,&bits,4);out->flags=flags;out->school=e[8];out->name[0]=0;
    if(U16(e+10)!=0xFFFF)string_at((int)U16(e+10),out->name,sizeof(out->name),0);
    return 1;
}
/* N effects of the AEFF list from FIRST into OUT (MAX at most); how many were read */
static int effects_at(uint32_t first,int n,aw_spell_effect_t *out,int max){
    unsigned char e[14];int i;
    if(n>max)n=max;
    for(i=0;i<n;i++){
        if(first+(uint32_t)i>=st->aeff.rows || !fetch(st->aeff.offset+14u*(first+(uint32_t)i),e,14))return i;
        out[i].effect=(int16_t)U16(e);out[i].skill=(signed char)e[2];out[i].attribute=(signed char)e[3];out[i].range=e[4];
        out[i].area=U16(e+6);out[i].duration=U16(e+8);out[i].magnitude_min=U16(e+10);out[i].magnitude_max=U16(e+12);
    }
    return n;
}
int AW_ActorSpellEffects(int spell,aw_spell_effect_t *out,int max){
    unsigned char r[4];
    if(!st || spell<0 || (uint32_t)spell>=st->aspe.rows || !fetch(st->aspe.offset+4u*(uint32_t)spell,r,4))return 0;
    return effects_at(U16(r),r[2],out,max);
}
int AW_ActorSpellFlags(int spell){
    unsigned char e[ASPT_BYTES];
    if(!st || spell<0 || (uint32_t)spell>=st->aspt.rows || !fetch(st->aspt.offset+(uint32_t)spell*ASPT_BYTES,e,ASPT_BYTES))return 0;
    return e[3];
}
/* RESIST-NORMAL-WEAPONS-61 (v0.0.62, aw_actorstate.h): the always-active spells' magnitudes of EFFECT */
float AW_ActorPassiveMagnitude(const aw_actor_t *a,int effect){
    int held[64],n,i,k,m,type,unit;aw_spell_effect_t e[AW_MADE_EFFECTS];float sum=0;aw_mgef_t mg;
    if(!st || !a || effect<0)return 0;
    /* UNDERWATER-BREATH-62 (v0.0.63-dev3: an Argonian read Water Breathing 0): an effect without a magnitude (the
     * game's NoMagnitude flag: Water Breathing, Water Walking, ...) counts 1 per spell, as the cast path does */
    unit=AW_ActorMagicEffect(effect,&mg) && (mg.flags&AW_MGEF_FLAG_NO_MAGNITUDE);
    n=AW_ActorSpells(a,held,64);
    for(i=0;i<n;i++){
        type=spell_type(held[i]);
        if(type<0 || type==0 || type==5)continue;          /* a castable spell or a power: only when cast */
        m=AW_ActorSpellEffects(held[i],e,AW_MADE_EFFECTS);
        for(k=0;k<m;k++)if(e[k].effect==effect)sum+=unit?1.0f:.5f*((float)e[k].magnitude_min+(float)e[k].magnitude_max);
    }
    return sum;
}
/* AMBIENT-SOUND-READ-IN-FRAME-68 (aw_actorstate.h): the same sums for every effect of the list, in one read of it */
#define PASSIVE_SUMS_MAX 32
int AW_ActorPassiveSums(const aw_actor_t *a,aw_passive_sum_t *out,int max,int *more){
    int held[64],n,i,k,m,j,type,count=0;aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t mg;short hits[PASSIVE_SUMS_MAX];
    if(more)*more=0;
    if(!st || !a || !out || max<1)return 0;
    if(max>PASSIVE_SUMS_MAX)max=PASSIVE_SUMS_MAX;
    n=AW_ActorSpells(a,held,64);
    for(i=0;i<n;i++){
        type=spell_type(held[i]);
        if(type<0 || type==0 || type==5)continue;          /* a castable spell or a power: only when cast */
        m=AW_ActorSpellEffects(held[i],e,AW_MADE_EFFECTS);
        for(k=0;k<m;k++){
            if(e[k].effect<0)continue;
            for(j=0;j<count && out[j].effect!=e[k].effect;j++){}
            if(j==count){
                if(count>=max){if(more)*more=1;continue;}   /* more kinds than the caller keeps: it asks one by one */
                out[j].effect=e[k].effect;out[j].value=0;hits[j]=0;count++;
            }
            out[j].value+=.5f*((float)e[k].magnitude_min+(float)e[k].magnitude_max);hits[j]++;
        }
    }
    /* an effect without a magnitude counts 1 per spell (UNDERWATER-BREATH-62), as AW_ActorPassiveMagnitude */
    for(j=0;j<count;j++)if(AW_ActorMagicEffect(out[j].effect,&mg) && (mg.flags&AW_MGEF_FLAG_NO_MAGNITUDE))out[j].value=(float)hits[j];
    return count;
}
/* the kept answers: one entry an actor (its list's sums), found again by the reference, the list as it is now (its
 * base and every change of it), the caller's generation, the pool's epoch and the table. 24 actors (the 16 fighters,
 * the player and a few more) x 12 kinds of effect: about 2.2 KiB, static. A list with more kinds is asked one by one
 * for the kinds not kept (counted). */
#define PASSIVE_ACTORS 24
#define PASSIVE_PAIRS 12
static struct {
    uint32_t ref,mix;unsigned long generation,epoch;const void *table;uint16_t base;unsigned char n,more,used;
    aw_passive_sum_t sum[PASSIVE_PAIRS];
} passive_kept[PASSIVE_ACTORS];
static int passive_next;
static unsigned long passive_counts[3];   /* lists read, answers from a kept list, asked one by one */
static uint32_t passive_mix(const aw_actor_t *a){
    uint32_t x=(uint32_t)a->nspells;int i;
    for(i=0;i<a->nspells;i++)x=x*31u+(uint32_t)a->spells[i].spell*5u+(uint32_t)(a->spells[i].change>0?1:2);
    return x;
}
float AW_ActorPassiveKept(const aw_actor_t *a,uint32_t ref,int effect,unsigned long generation){
    int i,k,more=0;uint32_t mix;
    if(!st || !a || effect<0)return 0;
    mix=passive_mix(a);
    for(i=0;i<PASSIVE_ACTORS;i++)
        if(passive_kept[i].used && passive_kept[i].ref==ref && passive_kept[i].mix==mix && passive_kept[i].base==a->base &&
           passive_kept[i].generation==generation && passive_kept[i].epoch==pool_epoch && passive_kept[i].table==(const void *)st)break;
    if(i<PASSIVE_ACTORS)passive_counts[1]++;
    else{
        /* the actor's own entry again when its list changed, else the next one in turn */
        for(i=0;i<PASSIVE_ACTORS && !(passive_kept[i].used && passive_kept[i].ref==ref);i++){}
        if(i==PASSIVE_ACTORS){i=passive_next;passive_next=(passive_next+1)%PASSIVE_ACTORS;}
        passive_kept[i].used=1;passive_kept[i].ref=ref;passive_kept[i].mix=mix;passive_kept[i].base=a->base;
        passive_kept[i].generation=generation;passive_kept[i].epoch=pool_epoch;passive_kept[i].table=(const void *)st;
        passive_kept[i].n=(unsigned char)AW_ActorPassiveSums(a,passive_kept[i].sum,PASSIVE_PAIRS,&more);
        passive_kept[i].more=(unsigned char)more;
        passive_counts[0]++;
    }
    for(k=0;k<passive_kept[i].n;k++)if(passive_kept[i].sum[k].effect==effect)return passive_kept[i].sum[k].value;
    if(passive_kept[i].more){passive_counts[2]++;return AW_ActorPassiveMagnitude(a,effect);}
    return 0;
}
void AW_ActorPassiveCounts(unsigned long out[3]){out[0]=passive_counts[0];out[1]=passive_counts[1];out[2]=passive_counts[2];}
/* --- enchantments (AENC, v0.0.61; PLAYER-CASTING-59): read when an item is used, strikes or is worn --- */
int AW_ActorEnchantCount(void){return st?(int)st->aenc.rows:0;}
int AW_ActorEnchant(int row,aw_enchant_t *out){
    unsigned char r[AENC_BYTES];
    if(!st || row<0 || (uint32_t)row>=st->aenc.rows || !fetch(st->aenc.offset+(uint32_t)row*AENC_BYTES,r,AENC_BYTES))return 0;
    out->type=r[2];out->flags=r[3];out->cost=f32(r+4);out->charge=f32(r+8);
    out->n=effects_at(U16(r+12),r[14],out->effect,AW_MADE_EFFECTS);
    return 1;
}
/* the folded id's row: a binary search on disk (about 10 probes for the masters' 795), the last answers kept */
#define ENCH_MEMO 16
static struct {char id[40];int row;const void *table;} ench_memo[ENCH_MEMO];static int ench_memo_next;
static void ench_forget(void){memset(ench_memo,0,sizeof(ench_memo));ench_memo_next=0;}
int AW_ActorEnchantFind(const char *id){
    char want[64],have[64];int low=0,high,i;
    if(!st || !id || !*id || !st->aenc.rows)return AW_ACTOR_NONE;
    for(i=0;i<63 && id[i];i++)want[i]=fold(id[i]);
    want[i]=0;
    for(i=0;i<ENCH_MEMO;i++)if(ench_memo[i].table==(const void *)st && !strcmp(ench_memo[i].id,want))return ench_memo[i].row;
    high=(int)st->aenc.rows-1;
    while(low<=high){
        int mid=(low+high)/2,cmp;unsigned char b[2];
        if(!fetch(st->aenc.offset+(uint32_t)mid*AENC_BYTES,b,2) || !string_of((int)U16(b),have,sizeof(have)))return AW_ACTOR_NONE;
        {const unsigned char *x=(const unsigned char *)have,*y=(const unsigned char *)want;
         while(*x && *x==*y){x++;y++;}cmp=*x<*y?-1:*x>*y;}
        if(!cmp){low=mid;break;}
        if(cmp<0)low=mid+1;else high=mid-1;
    }
    i=low<=high?low:AW_ACTOR_NONE;
    if(strlen(want)<sizeof(ench_memo[0].id)){
        int k=ench_memo_next;ench_memo_next=(ench_memo_next+1)%ENCH_MEMO;
        strcpy(ench_memo[k].id,want);ench_memo[k].row=i;ench_memo[k].table=(const void *)st;
    }
    return i;
}
/* the starting spells (APCS): the rule's settings and the ASPT rows, in the masters' order; how many */
int AW_ActorStartSpells(aw_start_settings_t *set,int *rows,int max){
    unsigned char h[APCS_HEAD],b[2];int i,n;
    if(!st || !st->apcs.bytes || !fetch(st->apcs.offset,h,APCS_HEAD))return 0;
    if(set){set->magicka_mult=f32(h);set->chance=f32(h+4);set->max=(int)U16(h+8);set->skill_min=(int)U16(h+10);
            set->cost_mult=f32(h+12);}
    n=(int)st->apcs.rows<max?(int)st->apcs.rows:max;
    for(i=0;i<n;i++){if(!fetch(st->apcs.offset+APCS_HEAD+2u*(uint32_t)i,b,2))return i;rows[i]=(int)U16(b);}
    return n;
}
/* --- things the player made: spells (Spellmaking) and enchanted items (Enchanting) ---
 * Bounded lists carried in the saved game (AWMD, AWEN); nothing allocated until the first is made. Older saves:
 * none. A made spell is the player's own (not an ASPT row); the casting code reads its effects from here. */
/* SAVE-MADE-RECORDS-64-CAP-66: a guard well above any game (a brewed potion is a made item: a long game brews
 * hundreds); the lists grow by doubling from 8, so an unused guard costs nothing. Was 64 fixed, the 65th refused. */
#define AW_MADE_MAX 1024
#define AW_MADE_FIRST 255   /* what the one-byte counts of the AWMD and AWEN blocks hold; the rest ride in AWM2 / AWE2 */
AW_RESIDENT_GROWS("made spells (Spellmaking)",AW_MADE_MAX,AW_MADE_SPELL_BYTES);
AW_RESIDENT_GROWS("enchanted items (Enchanting)",AW_MADE_MAX,AW_MADE_ITEM_BYTES);
typedef char aw_made_spell_fits[sizeof(aw_made_spell_t)<=AW_MADE_SPELL_BYTES?1:-1];
typedef char aw_made_item_fits[sizeof(aw_made_item_t)<=AW_MADE_ITEM_BYTES?1:-1];
static aw_made_spell_t *made_spells;static int made_spell_count,made_spell_cap;
static aw_made_item_t *made_items;static int made_item_count,made_item_cap;
/* room for one more of COUNT entries of BYTES in LIST (CAP its capacity): doubled up to MAX; 0 full or no memory */
static int grow_room(void **list,int count,int *cap,unsigned long bytes,int max){
    int want;void *grown;
    if(count<*cap)return 1;
    if(count>=max)return 0;
    want=*cap?*cap*2:8;if(want>max)want=max;
    if(!(grown=AW_TryRealloc(*list,bytes*(unsigned long)want)))return 0;
    *list=grown;*cap=want;return 1;
}
void AW_MadeReset(void){free(made_spells);made_spells=NULL;made_spell_count=made_spell_cap=0;free(made_items);made_items=NULL;made_item_count=made_item_cap=0;}
int AW_MadeSpellCount(void){return made_spell_count;}
int AW_MadeItemCount(void){return made_item_count;}
const aw_made_spell_t *AW_MadeSpellAt(int i){return i>=0 && i<made_spell_count?&made_spells[i]:NULL;}
const aw_made_item_t *AW_MadeItemAt(int i){return i>=0 && i<made_item_count?&made_items[i]:NULL;}
int AW_MadeSpellAdd(const aw_made_spell_t *s){
    void *list=made_spells;
    if(!s || s->effects<1 || s->effects>AW_MADE_EFFECTS || !grow_room(&list,made_spell_count,&made_spell_cap,sizeof(aw_made_spell_t),AW_MADE_MAX))return -1;
    made_spells=(aw_made_spell_t *)list;
    made_spells[made_spell_count]=*s;made_spells[made_spell_count].name[sizeof(s->name)-1]=0;
    return made_spell_count++;
}
int AW_MadeItemAdd(const aw_made_item_t *m){
    void *list=made_items;
    if(!m || m->effects<1 || m->effects>AW_MADE_EFFECTS || !grow_room(&list,made_item_count,&made_item_cap,sizeof(aw_made_item_t),AW_MADE_MAX))return -1;
    made_items=(aw_made_item_t *)list;
    made_items[made_item_count]=*m;made_items[made_item_count].name[sizeof(m->name)-1]=0;
    made_items[made_item_count].base[sizeof(m->base)-1]=0;
    return made_item_count++;
}
/* one effect as 14 bytes, the AEFF layout */
static void put_effect(unsigned char *q,const aw_spell_effect_t *e){
    q[0]=(unsigned char)((uint16_t)e->effect>>8);q[1]=(unsigned char)e->effect;q[2]=(unsigned char)e->skill;
    q[3]=(unsigned char)e->attribute;q[4]=e->range;q[5]=0;
    q[6]=(unsigned char)(e->area>>8);q[7]=(unsigned char)e->area;q[8]=(unsigned char)(e->duration>>8);q[9]=(unsigned char)e->duration;
    q[10]=(unsigned char)(e->magnitude_min>>8);q[11]=(unsigned char)e->magnitude_min;
    q[12]=(unsigned char)(e->magnitude_max>>8);q[13]=(unsigned char)e->magnitude_max;
}
static void get_effect(const unsigned char *p,aw_spell_effect_t *e){
    e->effect=(int16_t)U16(p);e->skill=(signed char)p[2];e->attribute=(signed char)p[3];e->range=p[4];
    e->area=(unsigned short)U16(p+6);e->duration=(unsigned short)U16(p+8);
    e->magnitude_min=(unsigned short)U16(p+10);e->magnitude_max=(unsigned short)U16(p+12);
}
/* "AWMD" u8 spells, each: name[32] u8 effects, 14 bytes an effect; then "AWEN" u8 items, each: base[40] name[32]
 * f32 charge (bits) f32 charge max u8 cast type u8 effects, 14 bytes an effect. The bytes written, -1 no room.
 * SAVE-MADE-RECORDS-64-CAP-66: the first AW_MADE_FIRST of each here (the one-byte counts); the rest in AW_MadeExportMore. */
static int made_spells_bytes(int from,int to){int i,n=0;for(i=from;i<to;i++)n+=33+14*made_spells[i].effects;return n;}
static int made_items_bytes(int from,int to){int i,n=0;for(i=from;i<to;i++)n+=82+14*made_items[i].effects;return n;}
static int put_spells(unsigned char *out,int from,int to){
    int i,j,at=0;
    for(i=from;i<to;i++){
        memcpy(out+at,made_spells[i].name,32);out[at+32]=(unsigned char)made_spells[i].effects;at+=33;
        for(j=0;j<made_spells[i].effects;j++,at+=14)put_effect(out+at,&made_spells[i].effect[j]);
    }
    return at;
}
static int put_items(unsigned char *out,int from,int to){
    int i,j,at=0;
    for(i=from;i<to;i++){
        uint32_t u;const aw_made_item_t *m=&made_items[i];
        memcpy(out+at,m->base,40);memcpy(out+at+40,m->name,32);
        memcpy(&u,&m->charge,4);out[at+72]=(unsigned char)(u>>24);out[at+73]=(unsigned char)(u>>16);out[at+74]=(unsigned char)(u>>8);out[at+75]=(unsigned char)u;
        memcpy(&u,&m->charge_max,4);out[at+76]=(unsigned char)(u>>24);out[at+77]=(unsigned char)(u>>16);out[at+78]=(unsigned char)(u>>8);out[at+79]=(unsigned char)u;
        out[at+80]=m->cast_type;out[at+81]=(unsigned char)m->effects;at+=82;
        for(j=0;j<m->effects;j++,at+=14)put_effect(out+at,&m->effect[j]);
    }
    return at;
}
int AW_MadeExport(unsigned char *out,int capacity){
    int at,s=made_spell_count<AW_MADE_FIRST?made_spell_count:AW_MADE_FIRST,it=made_item_count<AW_MADE_FIRST?made_item_count:AW_MADE_FIRST;
    if(10+made_spells_bytes(0,s)+made_items_bytes(0,it)>capacity)return -1;
    memcpy(out,"AWMD",4);out[4]=(unsigned char)s;at=5;
    at+=put_spells(out+at,0,s);
    memcpy(out+at,"AWEN",4);out[at+4]=(unsigned char)it;at+=5;
    at+=put_items(out+at,0,it);
    return at;
}
int AW_MadeExportMore(unsigned char *out,int capacity){
    int at,s=made_spell_count>AW_MADE_FIRST?made_spell_count-AW_MADE_FIRST:0,it=made_item_count>AW_MADE_FIRST?made_item_count-AW_MADE_FIRST:0;
    if(!s && !it)return 0;
    if(12+made_spells_bytes(AW_MADE_FIRST,made_spell_count)+made_items_bytes(AW_MADE_FIRST,made_item_count)>capacity)return -1;
    memcpy(out,"AWM2",4);out[4]=(unsigned char)(s>>8);out[5]=(unsigned char)s;at=6;
    at+=put_spells(out+at,AW_MADE_FIRST,made_spell_count);
    memcpy(out+at,"AWE2",4);out[at+4]=(unsigned char)(it>>8);out[at+5]=(unsigned char)it;at+=6;
    at+=put_items(out+at,AW_MADE_FIRST,made_item_count);
    return at;
}
/* N spells from P (END the block's end) added; the bytes read, -1 bad */
static int get_spells(const unsigned char *p,int bytes,int n){
    int i,j,at=0;
    for(i=0;i<n;i++){
        aw_made_spell_t s;
        if(at+33>bytes)return -1;
        memset(&s,0,sizeof(s));memcpy(s.name,p+at,32);s.name[31]=0;s.effects=p[at+32];at+=33;
        if(s.effects<1 || s.effects>AW_MADE_EFFECTS || at+14*s.effects>bytes)return -1;
        for(j=0;j<s.effects;j++,at+=14)get_effect(p+at,&s.effect[j]);
        if(AW_MadeSpellAdd(&s)<0)return -1;
    }
    return at;
}
/* The imported preset's AWID names the learnt spells even if the table changed.
 * Stage both lists first. Never call AW_MadeReset here: the current world's
 * made items and the actors that carry them belong to this game. */
int AW_ActorPresetSpells(const unsigned char *data,int bytes,int (*lookup)(const char *)){
    const unsigned char *tail,*ids,*p,*end,*custom;
    int count,i,k,n,at,old_cap,old_n,len,ok=0;
    aw_made_spell_t *old;
    struct aw_actor_spell_s *list;
    aw_actor_t *player;
    if(!data || !st || !lookup || bytes<28 || memcmp(data+bytes-4,"AWTR",4) ||
       u32(data+bytes-8)>(uint32_t)(bytes-8))return 0;
    n=AW_ActorStateIdsBytes(data,bytes-8);
    if(n<0 || (unsigned)n>u32(data+bytes-8))return 0;
    tail=data+bytes-8-u32(data+bytes-8);ids=data+bytes-8-n;
    if(ids-tail<23 || memcmp(tail,"AWPS",4) || (tail[4]!=1 && tail[4]!=2))return 0;
    at=12+38*tail[5]+(tail[4]==2?8:0);
    if(at+6>ids-tail || memcmp(tail+at,"AWKT",4))return 0;
    at+=6+(U16(tail+at+4)+7)/8;
    if(at+5>ids-tail || memcmp(tail+at,"AWMD",4))return 0;
    custom=tail+at;
    /* ids_walk already checked the lengths of all three tables. */
    p=ids+AW_ACTOR_IDS_HEAD;
    for(i=0;i<(int)(U16(ids+2)+U16(ids+4));i++)p+=3+p[2];
    count=U16(ids+6);
    if(count<1 || count>AW_ACTOR_SPELLS || !(player=AW_ActorPlayer()))return 0;
    if(change_entries+count-player->spells_capacity>AW_ACTOR_CHANGES_ALL)return 0;
    list=AW_TryMalloc(sizeof(*list)*count);
    if(!list)return 0;
    for(i=0;i<count;i++){
        char id[IDS_ID_MAX+1];
        len=p[2];memcpy(id,p+3,len);id[len]=0;p+=3+len;
        k=lookup(id);
        if(k<0 || (unsigned)k>=st->aspt.rows){free(list);return 0;}
        list[i].spell=(uint16_t)k;list[i].change=1;
    }
    old=made_spells;old_n=made_spell_count;old_cap=made_spell_cap;
    made_spells=NULL;made_spell_count=made_spell_cap=0;
    n=get_spells(custom+5,(int)(ids-custom-5),custom[4]);
    if(n>=0 && n+18<=ids-custom){
        end=custom+5+n;
        if(!memcmp(end,"AWEN",4) && !end[4] && !memcmp(end+5,"AWPL",4) &&
           AW_ActorPlayerSpellsBytes(end+5,(unsigned long)(ids-end-5))==ids-end-5 &&
           (int)U16(end+11)==count)ok=1;
    }
    if(!ok){
        free(list);free(made_spells);made_spells=old;made_spell_count=old_n;made_spell_cap=old_cap;return 0;
    }
    change_entries+=count-player->spells_capacity;
    free(old);free(player->spells);
    player->spells=list;player->nspells=player->spells_capacity=(unsigned char)count;
    return 1;
}
static int get_items(const unsigned char *p,int bytes,int n){
    int i,j,at=0;
    for(i=0;i<n;i++){
        aw_made_item_t m;uint32_t u;
        if(at+82>bytes)return -1;
        memset(&m,0,sizeof(m));memcpy(m.base,p+at,40);m.base[39]=0;memcpy(m.name,p+at+40,32);m.name[31]=0;
        u=u32(p+at+72);memcpy(&m.charge,&u,4);u=u32(p+at+76);memcpy(&m.charge_max,&u,4);
        m.cast_type=p[at+80];m.effects=p[at+81];at+=82;
        if(m.effects<1 || m.effects>AW_MADE_EFFECTS || at+14*m.effects>bytes)return -1;
        for(j=0;j<m.effects;j++,at+=14)get_effect(p+at,&m.effect[j]);
        if(AW_MadeItemAdd(&m)<0)return -1;
    }
    return at;
}
int AW_MadeImport(const unsigned char *p,int bytes){
    int n,at=5,k;
    AW_MadeReset();
    if(!p || bytes<10 || memcmp(p,"AWMD",4))return -1;
    n=p[4];
    if((k=get_spells(p+at,bytes-at,n))<0)goto bad;
    at+=k;
    if(at+5>bytes || memcmp(p+at,"AWEN",4))goto bad;
    n=p[at+4];at+=5;
    if((k=get_items(p+at,bytes-at,n))<0)goto bad;
    return at+k;
bad:
    AW_MadeReset();return -1;
}
int AW_MadeImportMore(const unsigned char *p,int bytes){
    int n,at=6,k,spells=made_spell_count,items=made_item_count;
    if(!p || bytes<12 || memcmp(p,"AWM2",4))return -1;
    n=(p[4]<<8)|p[5];
    if((k=get_spells(p+at,bytes-at,n))<0)goto bad;
    at+=k;
    if(at+6>bytes || memcmp(p+at,"AWE2",4))goto bad;
    n=(p[at+4]<<8)|p[at+5];at+=6;
    if((k=get_items(p+at,bytes-at,n))<0)goto bad;
    return at+k;
bad:
    made_spell_count=spells;made_item_count=items;   /* what the first blocks gave stays */
    return -1;
}
/* --- filled soul gems (Enchanting; Soultrap fills them): the gem's id and the soul's creature (its ACTB row, the
 * soul's value read from it); bounded, saved (AWSG), nothing until the first is filled --- */
#define AW_GEMS_MAX 1024     /* a guard (SAVE-MADE-RECORDS-64-CAP-66; was 64 fixed); the list grows by doubling from 8 */
#define AW_GEMS_FIRST 255    /* what the AWSG block's one-byte count holds; the rest ride in AWG2 */
#define AW_GEM_BYTES 44
AW_RESIDENT_GROWS("filled soul gems (Enchanting)",AW_GEMS_MAX,AW_GEM_BYTES);
typedef struct {char gem[40];uint16_t creature;uint16_t pad;} gem_t;
typedef char aw_gem_fits[sizeof(gem_t)<=AW_GEM_BYTES?1:-1];
static gem_t *gems;static int gem_count,gem_cap;
void AW_GemsReset(void){free(gems);gems=NULL;gem_count=gem_cap=0;}
int AW_GemCount(void){return gem_count;}
int AW_GemAdd(const char *gem,int creature){
    void *list=gems;
    if(!gem || !*gem || strlen(gem)>=sizeof(gems[0].gem) || creature<0 || creature>0xFFFE ||
       !grow_room(&list,gem_count,&gem_cap,sizeof(gem_t),AW_GEMS_MAX))return -1;
    gems=(gem_t *)list;
    strcpy(gems[gem_count].gem,gem);gems[gem_count].creature=(uint16_t)creature;gems[gem_count].pad=0;
    return gem_count++;
}
int AW_GemAt(int i,char *gem,int capacity,int *creature){
    if(i<0 || i>=gem_count || capacity<1)return 0;
    strncpy(gem,gems[i].gem,(size_t)capacity-1);gem[capacity-1]=0;*creature=gems[i].creature;
    return 1;
}
int AW_GemRemove(int i){
    if(i<0 || i>=gem_count)return 0;
    memmove(gems+i,gems+i+1,sizeof(gem_t)*(size_t)(gem_count-i-1));gem_count--;
    return 1;
}
/* the soul's value (the creature record's soul, ACTB): the charge an enchantment can hold */
int AW_GemSoul(int i){
    aw_actor_base_t b;
    if(i<0 || i>=gem_count || !AW_ActorBase(gems[i].creature,&b))return 0;
    return (int)b.soul;
}
/* "AWSG" u8 gems, each: u8 id length, the id, u16 creature row. The bytes written, -1 no room. The first AW_GEMS_FIRST
 * here; the rest in AW_GemsExportMore ("AWG2" u16 gems, the same records). */
static int gems_bytes(int from,int to){int i,n=0;for(i=from;i<to;i++)n+=3+(int)strlen(gems[i].gem);return n;}
static int put_gems(unsigned char *out,int from,int to){
    int i,at=0;
    for(i=from;i<to;i++){
        int len=(int)strlen(gems[i].gem);
        out[at]=(unsigned char)len;memcpy(out+at+1,gems[i].gem,(size_t)len);
        out[at+1+len]=(unsigned char)(gems[i].creature>>8);out[at+2+len]=(unsigned char)gems[i].creature;at+=3+len;
    }
    return at;
}
static int get_gems(const unsigned char *p,int bytes,int n){
    int i,at=0;char gem[40];
    for(i=0;i<n;i++){
        int len;
        if(at+1>bytes || (len=p[at])>=(int)sizeof(gem) || at+3+len>bytes)return -1;
        memcpy(gem,p+at+1,(size_t)len);gem[len]=0;
        if(AW_GemAdd(gem,(int)U16(p+at+1+len))<0)return -1;
        at+=3+len;
    }
    return at;
}
int AW_GemsExport(unsigned char *out,int capacity){
    int n=gem_count<AW_GEMS_FIRST?gem_count:AW_GEMS_FIRST;
    if(5+gems_bytes(0,n)>capacity)return -1;
    memcpy(out,"AWSG",4);out[4]=(unsigned char)n;
    return 5+put_gems(out+5,0,n);
}
int AW_GemsExportMore(unsigned char *out,int capacity){
    int n=gem_count>AW_GEMS_FIRST?gem_count-AW_GEMS_FIRST:0;
    if(!n)return 0;
    if(6+gems_bytes(AW_GEMS_FIRST,gem_count)>capacity)return -1;
    memcpy(out,"AWG2",4);out[4]=(unsigned char)(n>>8);out[5]=(unsigned char)n;
    return 6+put_gems(out+6,AW_GEMS_FIRST,gem_count);
}
int AW_GemsImport(const unsigned char *p,int bytes){
    int k;
    AW_GemsReset();
    if(!p || bytes<5 || memcmp(p,"AWSG",4))return -1;
    if((k=get_gems(p+5,bytes-5,p[4]))<0){AW_GemsReset();return -1;}
    return 5+k;
}
int AW_GemsImportMore(const unsigned char *p,int bytes){
    int k,before=gem_count;
    if(!p || bytes<6 || memcmp(p,"AWG2",4))return -1;
    if((k=get_gems(p+6,bytes-6,(p[4]<<8)|p[5]))<0){gem_count=before;return -1;}
    return 6+k;
}
/* --- ENCHANTING-61: the charges of the enchanted items other actors hold (aw_actorstate.h AW_ActorCharge), kept from
 * the first use that spends some until they are full again; nothing until then. The list grows by doubling from 8 to
 * AW_CHARGES_MAX; a full list keeps no new one (that item's next use finds it full: the engine before kept 16 for the
 * session and lost them all at a load). Before ENCHANTING-61 they lived in aw_cast.c, unsaved and kept through New
 * Game. --- */
#define AW_CHARGE_ENTRY 16          /* sizeof(charge_t); AW_CHARGE_BYTES is the saved record */
AW_RESIDENT_GROWS("enchanted item charges other actors hold (ENCHANTING-61)",AW_CHARGES_MAX,AW_CHARGE_ENTRY);
typedef struct {uint32_t reference;uint16_t item,pad;float charge,full;} charge_t;
typedef char aw_charge_fits[sizeof(charge_t)<=AW_CHARGE_ENTRY?1:-1];
static charge_t *charges;static int charge_count,charge_cap;
void AW_ChargesReset(void){free(charges);charges=NULL;charge_count=charge_cap=0;}
int AW_ChargeCount(void){return charge_count;}
static int charge_find(uint32_t reference,int item){
    int i;
    for(i=0;i<charge_count;i++)if(charges[i].reference==reference && charges[i].item==(uint16_t)item)return i;
    return -1;
}
static void charge_drop(int i){
    memmove(charges+i,charges+i+1,sizeof(charge_t)*(size_t)(charge_count-i-1));charge_count--;
}
float AW_ActorCharge(uint32_t reference,int item,float full){
    int i=item<0 || item>0xFFFF?-1:charge_find(reference,item);
    return i<0?full:charges[i].charge;
}
int AW_ActorChargeSet(uint32_t reference,int item,float full,float value){
    void *list=charges;int i;
    if(item<0 || item>0xFFFF || !(full>0) || !(value==value))return 0;
    if(value<0)value=0;
    i=charge_find(reference,item);
    if(value>=full){if(i>=0)charge_drop(i);return 1;}   /* full: OpenMW restacks it, nothing apart to keep */
    if(i<0){
        if(!grow_room(&list,charge_count,&charge_cap,sizeof(charge_t),AW_CHARGES_MAX))return 0;
        charges=(charge_t *)list;i=charge_count++;
        charges[i].reference=reference;charges[i].item=(uint16_t)item;charges[i].pad=0;
    }
    charges[i].charge=value;charges[i].full=full;
    return 1;
}
int AW_ActorChargeAt(int i,uint32_t *reference,int *item,float *charge,float *full){
    if(i<0 || i>=charge_count)return 0;
    if(reference)*reference=charges[i].reference;
    if(item)*item=charges[i].item;
    if(charge)*charge=charges[i].charge;
    if(full)*full=charges[i].full;
    return 1;
}
/* recharge.cpp rechargeItem: min(charge + rate x seconds, maximum); a full one goes from the list */
void AW_ChargesRecharge(float seconds,float rate){
    int i;
    if(!charge_count || !(seconds>0) || !(rate>0))return;
    for(i=charge_count-1;i>=0;i--){
        float v=charges[i].charge+rate*seconds;
        if(v>=charges[i].full)charge_drop(i);else charges[i].charge=v;
    }
}
int AW_ChargesForget(uint32_t reference){
    int i,n=0;
    for(i=charge_count-1;i>=0;i--)if(charges[i].reference==reference){charge_drop(i);n++;}
    return n;
}
static void put_u32(unsigned char *q,uint32_t u){q[0]=(unsigned char)(u>>24);q[1]=(unsigned char)(u>>16);q[2]=(unsigned char)(u>>8);q[3]=(unsigned char)u;}
int AW_ChargesExport(unsigned char *out,int capacity){
    int i,at=6;
    if(!charge_count)return 0;
    if(6+AW_CHARGE_BYTES*charge_count>capacity)return -1;
    memcpy(out,"AWNC",4);out[4]=(unsigned char)(charge_count>>8);out[5]=(unsigned char)charge_count;
    for(i=0;i<charge_count;i++,at+=AW_CHARGE_BYTES){
        uint32_t u;
        put_u32(out+at,charges[i].reference);
        out[at+4]=(unsigned char)(charges[i].item>>8);out[at+5]=(unsigned char)charges[i].item;
        memcpy(&u,&charges[i].charge,4);put_u32(out+at+6,u);
        memcpy(&u,&charges[i].full,4);put_u32(out+at+10,u);
    }
    return at;
}
int AW_ChargesImport(const unsigned char *p,int bytes){
    int i,n;
    AW_ChargesReset();
    if(!p || bytes<6 || memcmp(p,"AWNC",4))return -1;
    n=(int)U16(p+4);
    if(n<1 || n>AW_CHARGES_MAX || 6+AW_CHARGE_BYTES*n>bytes)return -1;
    for(i=0;i<n;i++){
        const unsigned char *q=p+6+AW_CHARGE_BYTES*i;float charge=f32(q+6),full=f32(q+10);
        if(!(full>0) || !(charge>=0) || !(charge<full) || !AW_ActorChargeSet(u32(q),(int)U16(q+4),full,charge)){
            AW_ChargesReset();return -1;}
    }
    return 6+AW_CHARGE_BYTES*n;
}
/* --- places a script revealed on the map (ShowMap; OpenMW guiextensions.cpp OpShowMap: every exterior cell whose
 * name starts with the text becomes known, aw_worldui.c ci_starts) --- the texts, kept for the map's place markers (INGAME-MAP-ORIGINAL-57) and
 * saved (AWMP); nothing until the first ShowMap. SAVE-REVEALED-PLACES-128-CAP-66: the list grows from the heap by
 * doubling to a guard far above the game (the dialogue results alone call ShowMap 249 times; was 128 fixed, the 129th
 * place neither revealed nor saved); the AWMP block keeps its one-byte count and the first 255, the rest ride in AWP2 */
#define AW_REVEALED_MAX 1024
#define AW_REVEALED_FIRST 255
#define AW_REVEALED_BYTES 32
AW_RESIDENT_GROWS("places revealed by ShowMap",AW_REVEALED_MAX,AW_REVEALED_BYTES);
static char (*revealed)[AW_REVEALED_BYTES];static int revealed_count,revealed_cap;
void AW_RevealedReset(void){free(revealed);revealed=NULL;revealed_count=revealed_cap=0;}
int AW_RevealedCount(void){return revealed_count;}
const char *AW_RevealedAt(int i){return i>=0 && i<revealed_count?revealed[i]:NULL;}
int AW_RevealedAdd(const char *text){
    int i;void *list=revealed;
    if(!text || !*text || strlen(text)>=AW_REVEALED_BYTES)return 0;
    for(i=0;i<revealed_count;i++)if(ci_equal(revealed[i],text))return 1;   /* known already */
    if(!grow_room(&list,revealed_count,&revealed_cap,AW_REVEALED_BYTES,AW_REVEALED_MAX))return 0;
    revealed=(char (*)[AW_REVEALED_BYTES])list;
    strcpy(revealed[revealed_count++],text);
    return 1;
}
/* the texts FROM..TO as the blocks hold them: u8 length and the text each */
static int revealed_bytes(int from,int to){int i,n=0;for(i=from;i<to;i++)n+=1+(int)strlen(revealed[i]);return n;}
static int put_revealed(unsigned char *out,int from,int to){
    int i,at=0;
    for(i=from;i<to;i++){int n=(int)strlen(revealed[i]);out[at]=(unsigned char)n;memcpy(out+at+1,revealed[i],(size_t)n);at+=1+n;}
    return at;
}
/* N texts from P added; the bytes read, -1 bad */
static int get_revealed(const unsigned char *p,int bytes,int n){
    int i,at=0;char text[AW_REVEALED_BYTES];
    for(i=0;i<n;i++){
        int len;
        if(at+1>bytes || (len=p[at])>=AW_REVEALED_BYTES || at+1+len>bytes)return -1;
        memcpy(text,p+at+1,(size_t)len);text[len]=0;at+=1+len;
        if(!AW_RevealedAdd(text))return -1;
    }
    return at;
}
/* "AWMP" u8 count (the first 255), each u8 length and the text. Bytes written, -1 no room. */
int AW_RevealedExport(unsigned char *out,int capacity){
    int n=revealed_count<AW_REVEALED_FIRST?revealed_count:AW_REVEALED_FIRST;
    if(5+revealed_bytes(0,n)>capacity)return -1;
    memcpy(out,"AWMP",4);out[4]=(unsigned char)n;
    return 5+put_revealed(out+5,0,n);
}
/* "AWP2" u16 count: the texts past the first 255. Bytes written (0 none), -1 no room. */
int AW_RevealedExportMore(unsigned char *out,int capacity){
    int n=revealed_count>AW_REVEALED_FIRST?revealed_count-AW_REVEALED_FIRST:0;
    if(!n)return 0;
    if(6+revealed_bytes(AW_REVEALED_FIRST,revealed_count)>capacity)return -1;
    memcpy(out,"AWP2",4);out[4]=(unsigned char)(n>>8);out[5]=(unsigned char)n;
    return 6+put_revealed(out+6,AW_REVEALED_FIRST,revealed_count);
}
int AW_RevealedImport(const unsigned char *p,int bytes){
    int k;
    AW_RevealedReset();
    if(!p || bytes<5 || memcmp(p,"AWMP",4))return -1;
    if((k=get_revealed(p+5,bytes-5,p[4]))<0){AW_RevealedReset();return -1;}
    return 5+k;
}
int AW_RevealedImportMore(const unsigned char *p,int bytes){
    int k,before=revealed_count;
    if(!p || bytes<6 || memcmp(p,"AWP2",4))return -1;
    if((k=get_revealed(p+6,bytes-6,(p[4]<<8)|p[5]))<0){revealed_count=before;return -1;}
    return 6+k;
}
