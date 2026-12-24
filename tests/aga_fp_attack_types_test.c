/* SPDX-License-Identifier: GPL-2.0-or-later
 * ATTACK-TYPE-ANIMS-62 (v0.0.76): the first-person arms play the attack the fight chose. The real aw_hand_models.c
 * (AW_HandModelsApply, AW_HandWeaponItemApply, AW_HandSwingGroup, AW_HandSwingFrame) with the real arms from parts of
 * aw_view.c (hand_parts_apply, and the swing block: hand_swing_frame, the swing's line of dbg camera swings), cut out by
 * tests/test_fp_attack_types.py into view_attack_slice.c; the table's groups, the fight's attack and the player's hands
 * stubbed. Every frame of a melee stance's swing (the hands' frames 18 to 27) is drawn from its slash or thrust group
 * when that is the attack, the chop from the stance's own frames; the weapon rides the frame drawn (its bone posed
 * there, or the baked tags at the stance's frame); a table without the groups (an older image, the werewolf's), the
 * baked arms, the bow, the spell stance and the light stance keep their own frames. Before v0.0.76 the arms played the
 * chop for every attack (no AW_HAND_SWING_FIRST: the fixture does not build). */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_hand_models.h"
#include "aw_torch.h"
#include "aw_skel.h"
#include "aw_animpick.h"
#include <assert.h>
#include <stdarg.h>
#ifndef AW_HAND_SWING_FIRST
#error "no first-person swings in this engine (aw_hand_models.h AW_HAND_SWING_FIRST, ATTACK-TYPE-ANIMS-62)"
#endif
extern int (*aw_hand_parts_apply)(const char *race,int female,int stance,int frame);   /* aw_hand_models.c */
client_state_t cl;aw_character_t aw_character;aw_race_t aw_races[16];int aw_race_count;
int com_filesize;
int r_framecount;
int aw_magic_cast_range=2;
int (*aw_hand_held_light)(float origin[3],float angles[3]);
static aw_held_light_t lamp;static int lamp_held;
const aw_held_light_t *AW_HeldLight(void){return lamp_held?&lamp:NULL;}
const aw_held_light_t *AW_HeldLightShown(void){return lamp_held?&lamp:NULL;}
int AW_TorchLoadHandAssets(void){return 1;}
void AW_TorchUseHandAssets(int enabled){(void)enabled;}
void AW_TorchReleaseLegacyCache(void){}
int AW_TorchFrame(void){return 0;}
int AW_TorchEquipped(void){return 0;}
/* the console: the last line printed */
static char said[1024];
void Con_Printf(char *fmt,...){va_list ap;va_start(ap,fmt);vsnprintf(said,sizeof(said),fmt,ap);va_end(ap);}
int Hunk_LowMark(void){return 0;}
void Hunk_FreeToLowMark(int mark){(void)mark;}
/* the hand catalogue (one appearance, the Nord man) and the weapon tags (every weapon stance; each frame's tag x is
 * the frame's number, so the frame the baked tags were read at shows in the item's place) */
#define TAG_STANCES AW_HAND_STANCES
static byte catalogue[8+196],tags[8+TAG_STANCES*28*24],tokens[8];
byte *COM_LoadHunkFile(char *name){
    if(!strcmp(name,"gfx/hand-models.awh")){com_filesize=sizeof(catalogue);return catalogue;}
    assert(!strcmp(name,"gfx/hand-weapons.aww"));com_filesize=sizeof(tags);return tags;
}
qboolean Mod_CanFindName(const char *name){(void)name;return 1;}
#define SWORD "progs/items/w_longsword.mdl"
static const char *const files[]={"progs/hands/nord_m.mdl","progs/hands/nord_m_t.mdl",SWORD};
static const int file_frames[]={28,8,1};
static model_t legacy,models[3],parts;
static int file_of(const char *name){
    int i;
    for(i=0;i<3;i++)if(!strcmp(files[i],name))return i;
    return -1;      /* any other file (the baked stance arms) is not in this image */
}
int COM_FOpenFile(char *name,FILE **file){
    byte header[84];int i=file_of(name);*file=NULL;
    if(i<0)return -1;
    memset(header,0,sizeof(header));memcpy(header,"IDPO",4);header[4]=6;header[68]=(byte)file_frames[i];
    *file=tmpfile();assert(*file);assert(fwrite(header,1,sizeof(header),*file)==sizeof(header));rewind(*file);
    return sizeof(header);
}
model_t *Mod_ForName(char *name,qboolean crash){
    int i=file_of(name);assert(!crash && i>=0);
    strcpy(models[i].name,name);models[i].type=mod_alias;models[i].numframes=file_frames[i];
    models[i].cache.data=&tokens[i];return &models[i];
}
void Cache_Free(cache_user_t *cache){assert(cache->data);cache->data=NULL;}
/* aw_inventory.c (inv_weapon_item): what the right hand holds (1 + the WEAP type; 0 nothing) */
static int held_value;
static int held_item(int *weapon,char model[64]){
    if(!held_value)return 0;
    *weapon=held_value;strcpy(model,SWORD);return 1;
}
static int magic_up,were_on;
static int magic_ready(void){return magic_up;}
static int werewolf_now(void){return were_on;}

/* ---- what the cut of aw_view.c reads (aw_view.c declares them so) ---- */
#define HAND_PART_FRAMES 28
#define HAND_PART_STANCES 14
static model_t *hpart_models[1]={&parts};
static const aw_skel_table_t *hparts_table;
static int hparts_shown,hparts_frame,hparts_left_layer=-1;
static int hand_parts_ready(const char *race,int female){(void)race;(void)female;return hparts_table!=NULL;}
/* the tables: the humanoid arms' (the stances' groups, then the swings), an older one (the stances only) and the
 * werewolf's (its stances and its sneak, no swings), each a list of named groups (aw_skel.c stubbed) */
typedef struct {const char *name;unsigned first,last;} group_t;
static const group_t humanoid_groups[]={
    {"hh",0,27},{"1h",28,55},{"2c",56,83},{"2w",84,111},{"bow",112,139},{"xb",140,167},{"1t",168,195},
    {"light",196,223},{"sps",224,251},{"spt",252,279},{"sp",280,307},{"pp",308,335},
    {"hh-slash",336,345},{"hh-thrust",346,355},{"1h-slash",356,365},{"1h-thrust",366,375},
    {"2c-slash",376,385},{"2c-thrust",386,395},{"2w-slash",396,405},{"2w-thrust",406,415}};
static const group_t werewolf_groups[]={
    {"hh",0,27},{"1h",28,55},{"2c",56,83},{"2w",84,111},{"bow",112,139},{"xb",140,167},{"1t",168,195},
    {"light",196,223},{"sps",224,251},{"spt",252,279},{"sp",280,307},{"pp",308,335},{"sneak",336,363},
    {"sneakgait",364,391}};
static aw_skel_table_t humanoid,older,werewolf;
static const group_t *groups_of(const aw_skel_table_t *t){return t==&werewolf?werewolf_groups:humanoid_groups;}
int AW_SkelGroup(const aw_skel_table_t *t,const char *name){
    int i;const group_t *g=groups_of(t);
    for(i=0;i<t->groups;i++)if(!strcmp(g[i].name,name))return i;
    return -1;
}
void AW_SkelGroupAt(const aw_skel_table_t *t,int index,aw_skel_group_t *out){
    const group_t *g=groups_of(t);
    assert(index>=0 && index<t->groups);
    memset(out,0,sizeof(*out));snprintf(out->name,sizeof(out->name),"%s",g[index].name);
    out->first=g[index].first;out->last=g[index].last;
}
/* the fight (aw_combat.c): the swing's attack and what chose it */
static int attack_now;static float move_fwd,move_side;static int best_now;
int AW_CombatPlayerAttackType(void){return attack_now;}
int AW_CombatSwingChoice(float *fwd,float *side);
int AW_CombatSwingChoice(float *fwd,float *side){*fwd=move_fwd;*side=move_side;return best_now;}
/* the player's hands (aw_hands.c: aw_hand_state 3 is the swing, from aw_hand_started) */
static edict_t player;static eval_t value;static float hand_state,hand_started;
eval_t *GetEdictFieldValue(edict_t *ed,char *field){
    assert(ed==&player);
    if(!strcmp(field,"aw_hand_state")){value._float=hand_state;return &value;}
    if(!strcmp(field,"aw_hand_started")){value._float=hand_started;return &value;}
    return NULL;
}
static edict_t *local_player(void){return &player;}
#include "view_attack_slice.c"

/* aw_view.c (hand_parts_bone_tag): the weapon bone posed at the frame the arms drew (its x the table frame) */
static int bone_ok=1,bone_frame=-1;
static int bone_tag(int hand,float tag[6]){
    int i;
    assert(hand==AW_HAND_RIGHT);
    for(i=0;i<6;i++)tag[i]=0;
    bone_frame=hparts_frame;tag[0]=(float)hparts_frame;
    return bone_ok;
}
static void put_u32(byte *p,unsigned long v){p[0]=(byte)(v>>24);p[1]=(byte)(v>>16);p[2]=(byte)(v>>8);p[3]=(byte)v;}
static void build(void){
    byte *p=catalogue+8;int s,f;
    memset(catalogue,0,sizeof(catalogue));memcpy(catalogue,"AWH1",4);catalogue[5]=1;catalogue[7]=196;
    strcpy((char *)p,"nord");sprintf((char *)p+68,"%s",files[0]);sprintf((char *)p+132,"%s",files[1]);
    memset(tags,0,sizeof(tags));memcpy(tags,"AWW1",4);tags[5]=TAG_STANCES;tags[7]=AW_HAND_WEAPON_FRAMES;
    for(s=0;s<TAG_STANCES;s++)for(f=0;f<AW_HAND_WEAPON_FRAMES;f++)put_u32(tags+8+(s*AW_HAND_WEAPON_FRAMES+f)*24,
                                                                         (unsigned long)f*65536UL);
    strcpy(legacy.name,"progs/v_nord.mdl");legacy.type=mod_alias;legacy.cache.data=&tokens[7];
    aw_race_count=1;strcpy(aw_races[0].id,"nord");
    humanoid.frames=416;humanoid.groups=(int)(sizeof(humanoid_groups)/sizeof(humanoid_groups[0]));
    older.frames=336;older.groups=12;
    werewolf.frames=392;werewolf.groups=(int)(sizeof(werewolf_groups)/sizeof(werewolf_groups[0]));
}
/* one frame of the first-person view at the hands' FRAME: the arms (AW_HandModelsApply), then the right hand's item
 * (AW_HandWeaponItemApply), as r_main.c R_DrawViewModel draws them. Returns the arms' table frame (-1: not the arms
 * from parts); *ITEM_X the item's place (its tag's x), -1 none drawn. */
static int frame_drawn(int frame,float *item_x){
    int drawn;
    cl.viewent.model=&legacy;cl.viewent.frame=frame;
    memset(cl.viewent.origin,0,sizeof(cl.viewent.origin));memset(cl.viewent.angles,0,sizeof(cl.viewent.angles));
    bone_frame=-1;
    assert(AW_HandModelsApply());
    drawn=cl.viewent.model==&parts?cl.viewent.frame:-1;
    *item_x=AW_HandWeaponItemApply()?cl.viewent.origin[0]:-1;
    return drawn;
}
/* the stance's swing with ATTACK: each of its 28 frames as drawn, against the stance's own and the group's (FIRST: the
 * group's first frame, -1 the stance's own swing) */
static void swing_is(int stance,int attack,int first,int item){
    int f,want;float x;
    attack_now=attack;
    for(f=0;f<AW_HAND_WEAPON_FRAMES;f++){
        want=first>=0 && f>=AW_HAND_SWING_FIRST && f<AW_HAND_SWING_FIRST+AW_HAND_SWING_FRAMES?
             first+f-AW_HAND_SWING_FIRST:stance*AW_HAND_WEAPON_FRAMES+f;
        if(frame_drawn(f,&x)!=want){
            fprintf(stderr,"stance %d attack %d frame %d: drawn %d, wanted %d\n",stance,attack,f,cl.viewent.frame,want);
            assert(0);
        }
        if(item){assert(bone_frame==want && x==(float)want);}   /* the weapon on the bone posed at the frame drawn */
        else assert(x==-1);
    }
}
int main(void){
    float x;int f,first;
    build();AW_HandModelsLoad();
    aw_hand_weapon_item=held_item;aw_hand_parts_apply=hand_parts_apply;aw_hand_parts_bone_tag=bone_tag;
    aw_hand_weapon_hidden=magic_ready;aw_hand_werewolf=werewolf_now;
    aw_hand_swing_frame=hand_swing_frame;     /* as aw_view.c AW_ViewInit installs it */
    hparts_table=&humanoid;
    /* 0. the pure rules: the groups by stance and attack, the frame */
    assert(!strcmp(AW_HandSwingGroup(0,1),"hh-slash") && !strcmp(AW_HandSwingGroup(1,2),"1h-thrust"));
    assert(!strcmp(AW_HandSwingGroup(2,1),"2c-slash") && !strcmp(AW_HandSwingGroup(3,2),"2w-thrust"));
    assert(!AW_HandSwingGroup(1,0) && !AW_HandSwingGroup(4,1) && !AW_HandSwingGroup(-1,1) && !AW_HandSwingGroup(1,3));
    {   int firsts[AW_HAND_SWING_STANCES*AW_HAND_SWING_ATTACKS]={-1,336,346,-1,356,366,-1,376,-1,-1,396,406};
        assert(AW_HandSwingFrame(1,18,1,firsts)==356 && AW_HandSwingFrame(1,27,2,firsts)==375);
        assert(AW_HandSwingFrame(1,17,1,firsts)==45 && AW_HandSwingFrame(1,20,0,firsts)==48);   /* before; the chop */
        assert(AW_HandSwingFrame(2,22,2,firsts)==78);           /* 2c-thrust not in this table: the stance's own */
        assert(AW_HandSwingFrame(4,22,1,firsts)==134 && AW_HandSwingFrame(7,22,2,firsts)==218);   /* bow, light */
        assert(AW_HandSwingFrame(10,22,1,firsts)==302 && AW_HandSwingFrame(1,22,1,NULL)==50);   /* spell; no table */
    }
    /* 1. a one-handed long blade (1 + WEAP type 1): the chop the stance's own frames, the slash and the thrust their
     *    groups, frame for frame; the weapon on the bone posed at the frame drawn */
    held_value=2;
    swing_is(1,0,-1,1);swing_is(1,1,356,1);swing_is(1,2,366,1);
    /* 2. a short blade (1), a one-handed blunt weapon (4) and axe (8): the same one-handed swings */
    held_value=1;swing_is(1,1,356,1);held_value=4;swing_is(1,2,366,1);held_value=8;swing_is(1,1,356,1);
    /* 3. two-handed close: a long blade (3), a warhammer (5), an axe (9); two-handed wide: a staff (6), a spear (7) */
    held_value=3;swing_is(2,1,376,1);held_value=5;swing_is(2,2,386,1);held_value=9;swing_is(2,0,-1,1);
    held_value=6;swing_is(3,1,396,1);held_value=7;swing_is(3,2,406,1);swing_is(3,0,-1,1);
    /* 4. the fists (nothing in the right hand): the hand-to-hand group's slash and thrust, as the body plays them */
    held_value=0;swing_is(0,1,336,0);swing_is(0,2,346,0);swing_is(0,0,-1,0);
    /* 5. a bow (1 + 9): its own frames whatever the attack, the bow on them */
    held_value=10;swing_is(4,1,-1,1);swing_is(4,2,-1,1);
    /* 6. magic ready: the spell stance (target, 8 + 2), its own frames */
    held_value=2;magic_up=1;swing_is(10,1,-1,0);magic_up=0;
    /* 7. a light held, nothing drawn: the light stance (7), its own frames (the bare hand's chop) */
    held_value=0;lamp_held=1;swing_is(7,2,-1,0);lamp_held=0;
    /* 8. an older image's table (no swing groups): the stance's own chop for every attack; the group lookup is made
     *    again for the table (aw_view.c swing_table) */
    hparts_table=&older;held_value=2;swing_is(1,1,-1,1);swing_is(1,2,-1,1);
    /* 9. the werewolf's table (its stances and sneak, no swings): its claws chop for every attack */
    hparts_table=&werewolf;were_on=1;held_value=0;swing_is(0,1,-1,0);were_on=0;
    hparts_table=&humanoid;
    /* 10. the baked arms (aw_hand_parts 0): no arms from parts; the weapon's baked tags at the stance's frame */
    aw_hand_parts_apply=NULL;held_value=2;attack_now=1;
    for(f=AW_HAND_SWING_FIRST;f<AW_HAND_WEAPON_FRAMES;f++)assert(frame_drawn(f,&x)==-1);
    aw_hand_parts_apply=hand_parts_apply;
    /* 11. no weapon bone this frame: the weapon's baked tags are read at the stance's frame of the swing (18 to 27),
     *     never at the group's table frame (before the swing block kept that frame, a slash put the weapon at the
     *     swing's last tag for its whole length) */
    bone_ok=0;held_value=2;attack_now=1;
    for(f=AW_HAND_SWING_FIRST;f<AW_HAND_WEAPON_FRAMES;f++){
        first=frame_drawn(f,&x);assert(first==356+f-AW_HAND_SWING_FIRST && x==(float)f);
    }
    bone_ok=1;
    /* 12. the swing's line (dbg camera swings on): one line when the swing ends, naming the attack, the arms' group
     *     and whether it follows the attack, the frames drawn and what chose it */
    swings_on=1;held_value=2;attack_now=1;move_fwd=0;move_side=1;best_now=0;
    hand_state=3;hand_started=10;said[0]=0;
    for(f=AW_HAND_SWING_FIRST;f<AW_HAND_WEAPON_FRAMES;f++)frame_drawn(f,&x);
    assert(!said[0]);                                   /* still swinging: nothing yet */
    hand_state=2;swing_track();
    assert(!strcmp(said,"Swing: slash; arms 1h-slash follows the attack; body not drawn; frames: arms 356..365 (drawn 10 "
                        "times), body -1..-1 (drawn 0 times); chosen by the movement at its start: forward 0.00, side "
                        "1.00\n"));
    /* the body's swing (third person), the best attack choosing */
    best_now=1;attack_now=2;hand_state=3;hand_started=20;said[0]=0;
    swing_note_body("weapontwowide","thrust start",1200);swing_note_body("weapontwowide","thrust start",1214);
    hand_state=2;swing_track();
    assert(!strcmp(said,"Swing: thrust; arms not drawn; body weapontwowide thrust start follows the attack; frames: arms "
                        "-1..-1 (drawn 0 times), body 1200..1214 (drawn 2 times); chosen by the best attack "
                        "(aw_combat_best_attack 1)\n"));
    /* what does not follow: the older table's chop for a slash, the body's chop for a thrust, a swing over two groups */
    hparts_table=&older;best_now=0;attack_now=1;hand_state=3;hand_started=30;said[0]=0;
    for(f=AW_HAND_SWING_FIRST;f<AW_HAND_WEAPON_FRAMES;f++)frame_drawn(f,&x);
    swing_note_body("weapononehand","chop start",900);
    hand_state=2;swing_track();
    assert(strstr(said,"Swing: slash; arms 1h does NOT follow the attack; body weapononehand chop start does NOT follow "
                       "the attack; frames: arms 46..55 (drawn 10 times), body 900..900 (drawn 1 times)"));
    hparts_table=&humanoid;attack_now=0;hand_state=3;hand_started=40;said[0]=0;
    frame_drawn(18,&x);attack_now=1;frame_drawn(19,&x);                    /* an attack that changed half way */
    hand_state=2;swing_track();
    assert(strstr(said,"Swing: chop; arms 1h does NOT follow the attack;") && strstr(said,"(drawn 2 times, two groups)"));
    /* a new swing started before the last one's end was seen prints the last one first */
    attack_now=2;hand_state=3;hand_started=50;said[0]=0;frame_drawn(20,&x);
    hand_started=51;attack_now=0;frame_drawn(18,&x);
    assert(strstr(said,"Swing: thrust; arms 1h-thrust follows the attack;"));
    hand_state=2;swing_track();assert(strstr(said,"Swing: chop; arms 1h follows the attack;"));
    /* off: no line */
    swings_on=0;hand_state=3;hand_started=60;said[0]=0;frame_drawn(22,&x);hand_state=2;frame_drawn(0,&x);
    assert(!said[0]);
    puts("The first-person arms play the fight's attack: each melee stance's slash and thrust frame for frame, the "
         "chop its own; the weapon on the frame drawn; the older table, the werewolf, the baked arms, the bow, the spell "
         "and the light stances their own frames; one line per swing.");
    return 0;
}
