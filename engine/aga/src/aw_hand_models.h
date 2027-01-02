/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_HAND_MODELS_H
#define AW_HAND_MODELS_H
#define AW_BLOCK_FRAMES 8
#define AW_BLOCK_APPEARANCES 32
typedef struct {char race[64],model[64];int female;} aw_block_appearance_t;
typedef struct {
    int count,hold;
    float duration,hit,time[AW_BLOCK_FRAMES],tag[AW_BLOCK_FRAMES][6];
    aw_block_appearance_t appearance[AW_BLOCK_APPEARANCES];
} aw_block_view_t;
typedef struct {int mode;float phase;} aw_block_clock_t;
int AW_BlockViewDecode(aw_block_view_t *,const unsigned char *,int);
int AW_BlockPlayback(const aw_block_view_t *,aw_block_clock_t *,int,float,float);
/* base angles and returned angles use the alias renderer's negated pitch.
 * Local tag angles use ordinary AngleVectors pitch/yaw/roll. */
void AW_BlockCompose(const float base_origin[3],const float base_angles[3],
                     const float tag[6],float origin[3],float angles[3]);
/* Inventory installs this only for an actual owned, equipped shield alias. */
extern int (*aw_hand_block_item)(char id[64],char model[64]);
int AW_HandBlockApply(void);
int AW_HandBlockItemApply(void);
/* BLOCK-HIDES-WEAPON-79: the guard's arms and the shield's tags are this many units further forward along the view than
 * the stance arms and the weapon's tags (tools/prepare_torch.py VIEW_OFFSET, tools/prepare_block_view.py). */
#define AW_BLOCK_VIEW_FORWARD 4.0f
/* First-person weapons (PLAYER-GEAR-VISUAL-59, FIRST-PERSON-WEAPONS-56): the player's equipped melee weapon in the
 * hand. The builder (tools/prepare_hand_catalog.py) bakes, per appearance, one arms model per stance of
 * base_anim.1st.nif with the same 28-frame contract as the bare hands (idle 8, draw 6, lower 4, swing 10):
 * <hands model stem>_1h.mdl (one-handed), _2c.mdl (two-handed close), _2w.mdl (two-handed wide); and once,
 * gfx/hand-weapons.aww: "AWW1", 0, the stance count, 0, the frame count (28), then per stance and frame the Weapon
 * Bone tag in the view model's space (origin, angles: 6 big-endian 16.16 values, the AWB1 tag form). The weapon
 * itself is the item's own model (one per mesh, the item model table), drawn as one more alias entity on that tag,
 * only while armed: the bare-hand frame costs nothing more. */
/* v0.0.61 (FIRST-PERSON-WEAPONS-56): three more stances, bow, crossbow and thrown, in the table and the tags (an
 * older image's table has three: those weapons keep the bare hands there); they have no baked arms. */
#define AW_HAND_STANCES 6
#define AW_HAND_WEAPON_FRAMES 28
typedef struct {int stances;float tag[AW_HAND_STANCES][AW_HAND_WEAPON_FRAMES][6];} aw_hand_weapons_t;
/* The stance of an inventory item's weapon value (1 + the record's weapon type; 0 none): 0 one-handed, 1 two-handed
 * close, 2 two-handed wide, 3 bow, 4 crossbow, 5 thrown, AW_HAND_PICKPROBE_STANCE - 1 for AW_HAND_PICKPROBE_ITEM (a
 * lockpick or probe, the arms from parts only), -1 none (hand to hand, ammunition). Pure. */
int AW_HandStance(int weapon);
/* 1 and OUT filled when RAW is a complete gfx/hand-weapons.aww. Pure. */
int AW_HandWeaponsDecode(aw_hand_weapons_t *out,const unsigned char *raw,int size);
/* An item model path the hands may draw: progs/inv/ or progs/items/, lower case, ".mdl", no "..". Pure. */
int AW_HandItemPath(const char *path);
/* Inventory installs this: 1 with the weapon value and model of the right-hand weapon the player has equipped. */
extern int (*aw_hand_weapon_item)(int *weapon,char model[64]);
/* After the hands are drawn: 1 with cl.viewent set to the equipped weapon on its tag for this frame. */
int AW_HandWeaponItemApply(void);
/* PICKPROBE-HELD-MODEL-70 (dbg camera): the right hand's item model the first-person view drew last (its model path;
 * "" none), the arms' stance it was drawn in (*STANCE: 1 one-handed .. 6 thrown, AW_HAND_PICKPROBE_STANCE; -1 none) and
 * whether it rode the arms' weapon bone (*ON_BONE 1) or the baked tags (0). */
const char *AW_HandWeaponDrawn(int *stance,int *on_bone);
/* HELD-LIGHT-OWN-MODEL-61: the arms from parts' light stance (the first-person table's eighth group, 'light': the bare
 * hands with the left arm on the original's torch group; tools/prepare_player_fp_parts.py LIGHT_STANCE), and after the
 * arms are drawn, 1 with cl.viewent set to the held light's own model on their shield bone for this frame. */
#define AW_HAND_LIGHT_STANCE 7
int AW_HandLightItemApply(void);
/* FP-TORCH-HAND-REGRESSION-67: ONE placement of a held item in first person, for both hands, as the original carries
 * it (OpenMW 0.51 npcanimation.cpp, read not copied: a carried light or a shield on "Shield Bone", the weapon on "Weapon
 * Bone", of the first-person skeleton the arms are drawn on) and as our third person does (aw_view.c parts_draws): the
 * view model's place, then that hand's bone of the arms from parts at their frame (BONE_TAG, aw_view.c
 * hand_parts_bone_tag), then the item's own carried place on the bone (CARRIED: a light's carried-light offset, its
 * .hld; NULL none). Nothing else: no offset from the view. Before, a held light was also moved 4 units forward along
 * the view (AW_HAND_LIGHT_FORWARD, the baked torch arms' view offset, cd67bdcf, v0.0.61) while the arms it rides were
 * not: its grip sat 4.00 units from the shield bone, off the hand. Pure. */
#define AW_HAND_RIGHT 0
#define AW_HAND_LEFT 1
void AW_HandItemPlace(const float view_origin[3],const float view_angles[3],const float bone_tag[6],
                      const float carried[6],float origin[3],float angles[3]);
/* PLAYER-CASTING-59 (v0.0.66): the spell stance of the arms from parts, one per spell range (the first-person table's
 * groups 'sps', 'spt', 'sp' after the light: tools/prepare_player_fp_parts.py SPELL_STANCES): AW_HAND_SPELL_STANCE +
 * aw_magic_cast_range (0 self, 1 touch, 2 target). The baked arms carry one spell stance of their own, the target cast:
 * <hands model stem>_sp.mdl (tools/prepare_hand_catalog.py SPELL_STANCE). Each holds the original's open hands
 * (idlespell), raising and lowering (spellcast equip, unequip) and the cast in the attack's 10 frames, the spell's
 * release on the attack's frame AW_HAND_CAST_RELEASE_FRAME (tools/prepare_hands.py SPELL_RELEASE_FRAME). */
#define AW_HAND_SPELL_STANCE 8
/* PICKPROBE-HELD-MODEL-70 (v0.0.73): a lockpick or probe in the right hand, held as the original holds it (OpenMW 0.51
 * mwmechanics/weapontype.cpp getActiveWeapon: a Lockpick or Probe carried right is the PickProbe weapon type, short
 * group '1h', long group 'pickprobe'; mwrender/npcanimation.cpp draws its own mesh on the weapon bone; read, not
 * copied). The hand item hook (aw_hand_weapon_item) gives AW_HAND_PICKPROBE_ITEM as its weapon value, above every
 * weapon's 1 + WEAP type; its stance of the arms from parts is the first-person table's 'pp' group after the spell
 * stances (tools/prepare_player_fp_parts.py TOOL_STANCES: idle1h, then 'pickprobe' equip, unequip and its use in the
 * swing's 10 frames). No baked arms or tags hold it: with the arms from parts only, on their weapon bone; a table
 * without the group (an older image) holds it in the one-handed stance, as the original falls back to the one-handed
 * long blade's group (character.cpp getWeaponAnimation). AW_HandStance(AW_HAND_PICKPROBE_ITEM) is
 * AW_HAND_PICKPROBE_STANCE - 1. */
#define AW_HAND_PICKPROBE_ITEM 64
#define AW_HAND_PICKPROBE_STANCE 11
#define AW_HAND_CAST_RELEASE_FRAME 6
#define AW_HAND_CAST_FRAMES 10
/* ATTACK-TYPE-ANIMS-62 (v0.0.76): the first-person arms play the attack the fight chose. A melee stance's own swing (the
 * hands' frames AW_HAND_SWING_FIRST .. +AW_HAND_SWING_FRAMES-1, the punch clip of gfx/hand-anims.txt: tools/hand_metadata.py
 * CLIPS) is the chop; the arms from parts' table holds, after its stances, a slash and a thrust of 10 frames for each of
 * the stances 0 (the bare hands) to AW_HAND_SWING_STANCES-1 (two-handed wide), the groups AW_HandSwingGroup names
 * (tools/prepare_player_fp_parts.py SWING_STANCES), each on the chop's clock: the blow lands on the same frame in all
 * three. The attack is the fight's own (aw_combat.c AW_CombatPlayerAttackType: the movement at the swing's start, or the
 * best attack), the one the damage and the third-person body take (OpenMW 0.51 character.cpp, read not copied: the
 * player's attack type picks '<attack> start' .. '<attack> <size> follow stop' of the weapon's group, hand to hand
 * included). Without the group (the baked arms, aw_hand_parts 0; an older image; the werewolf's claws; the bare hand
 * beside a held light, whose stance is the light's) the stance's own chop plays, as before. */
#define AW_HAND_SWING_FIRST 18
#define AW_HAND_SWING_FRAMES 10
#define AW_HAND_SWING_STANCES 4
#define AW_HAND_SWING_ATTACKS 3     /* 0 chop, 1 slash, 2 thrust: aw_animpick.h AW_PA_CHOP, AW_PA_SLASH, AW_PA_THRUST */
/* The table's group of STANCE's (0 .. AW_HAND_SWING_STANCES-1) swing of ATTACK (1 slash, 2 thrust): "1h-slash"; NULL for
 * the chop (the stance's own frames) or any other stance. Pure. */
const char *AW_HandSwingGroup(int stance,int attack);
/* The arms' table frame at the stance's FRAME (0..27) for the swing's ATTACK. FIRSTS[stance x AW_HAND_SWING_ATTACKS +
 * attack] is the first frame of that stance's AW_HandSwingGroup in the table (-1 none; the chop's entry is not read). A
 * frame of the swing whose group the table holds plays that group's frame (FIRSTS + FRAME - AW_HAND_SWING_FIRST); every
 * other frame, stance and attack the stance's own (STANCE x 28 + FRAME). Pure. */
int AW_HandSwingFrame(int stance,int frame,int attack,const int *firsts);
/* aw_view.c installs it (hand_swing_frame): the table frame the arms from parts draw for the stance's FRAME, AT the
 * stance's own (its table's groups looked up once, the fight's attack read); NULL in fixtures without it (AT). */
extern int (*aw_hand_swing_frame)(int stance,int frame,int at);
/* aw_cast.c sets it from the selected spell's first effect (AW_PR_SELF, AW_PR_TOUCH, AW_PR_TARGET); 2 when none */
extern int aw_magic_cast_range;
/* aw_cast.c, a cast that goes: the hands play the cast (the attack clip) from the ready stance. 1 = started. */
int AW_HandsCastStart(void);
/* aw_view.c: the arms from parts' bone of HAND (AW_HAND_RIGHT the weapon bone, AW_HAND_LEFT the shield bone) at the
 * frame drawn now, as a tag in the view model's space (AW_SkelBoneTag at the parts' 0.25 scale); 0 none */
extern int (*aw_hand_parts_bone_tag)(int hand,float tag[6]);
/* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67, aw_view.c: the arms from parts applied this frame take their left arm from the
 * light stance (AW_HAND_LIGHT_STANCE) at the hands' FRAME (0..27), over the stance applied, in the drawing and in the
 * bone tags; 0 when the table has no light stance or no left arm root (the stance applied stays whole). The layer ends
 * with the next aw_hand_parts_apply. NULL in fixtures without it. */
extern int (*aw_hand_parts_left_light)(int frame);
/* WEREWOLF-BODY-63 (v0.0.68), aw_view.c: 1 while the first-person arms are the werewolf's (its robe worn and the image
 * has it): AW_HandModelsApply then draws the arms from parts at the bare hands' stance whatever is equipped, readied or
 * carried (a werewolf holds nothing, its claws strike as the fists do). NULL in fixtures without it. */
extern int (*aw_hand_werewolf)(void);
/* WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74 (v0.0.74): the werewolf's paws while it sneaks with its claws put away, as
 * the original draws them (OpenMW 0.51, read not copied: no rule of its own, the werewolf's own first-person animation
 * holds the paws below the view in its idle, walk and run and in the view in its sneak groups;
 * mwmechanics/character.cpp idlesneak 2381-2382, the sneak gaits 2300-2321 with the side rule 2088, the lead-in and loop
 * 752-753, the rate 740-748 and 2403-2408; the full account in tools/werewolf_parts.py SNEAK_STANCES). Only the
 * werewolf's first-person table holds them, as two stances after the lockpick's: AW_HAND_WERE_SNEAK_FRAMES frames,
 * idlesneak's AW_HAND_WERE_SNEAK_IDLE_FRAMES over its loop, then per gait (forward, back, left, right)
 * AW_HAND_WERE_SNEAK_LEAD_FRAMES of its lead-in and AW_HAND_WERE_SNEAK_LOOP_FRAMES of its loop; the durations are the
 * original's. A table without them (an older image) shows nothing while sneaking, as before. */
#define AW_HAND_WERE_SNEAK_STANCE 12
#define AW_HAND_WERE_SNEAK_STANCES 2
#define AW_HAND_WERE_SNEAK_FRAMES (AW_HAND_WERE_SNEAK_STANCES*AW_HAND_WEAPON_FRAMES)
#define AW_HAND_WERE_SNEAK_IDLE_FRAMES 8
#define AW_HAND_WERE_SNEAK_LEAD_FRAMES 4
#define AW_HAND_WERE_SNEAK_LOOP_FRAMES 8
#define AW_HAND_WERE_SNEAK_IDLE_SECONDS 2.0f
#define AW_HAND_WERE_SNEAK_GAIT_SECONDS (4.0f/3.0f)   /* each gait's lead-in, and its loop */
enum {AW_WERE_SNEAK_STILL,AW_WERE_SNEAK_FORWARD,AW_WERE_SNEAK_BACK,AW_WERE_SNEAK_LEFT,AW_WERE_SNEAK_RIGHT};
/* The sneak's movement at FWD and SIDE (units a second along the view's heading and to its right) and the ground SPEED:
 * still under 1 unit a second (aw_anim.c's moving line), sideways when the side movement is over twice the forward one
 * (character.cpp 2088), else forward (FWD >= 0) or back. Pure. */
int AW_HandWereSneakMove(float fwd,float side,float speed);
/* The paws' clock: MOVE the group played (-1: not sneaking, the next show starts again), IDLE the seconds into
 * idlesneak, GAIT into the gait from its 'start' (its lead-in, then its loop). */
typedef struct {int move;float idle,gait;} aw_were_sneak_t;
/* One step of DT seconds at MOVE (AW_WERE_SNEAK_*) and the gait's RATE (AW_PickSneakRate): a group other than the one
 * played starts at its start (the idle too, after a movement); the frame of the sneak stances it shows, 0 ..
 * AW_HAND_WERE_SNEAK_FRAMES-1 (the stance AW_HAND_WERE_SNEAK_STANCE + frame / 28, at frame % 28). Pure. */
int AW_HandWereSneakStep(aw_were_sneak_t *clock,int move,float dt,float rate);
/* aw_view.c installs it: the sneak stances' frame (0 .. AW_HAND_WERE_SNEAK_FRAMES-1) while the first-person view shows
 * the werewolf's sneak paws (the werewolf's look, sneaking, the hands put away, first person, its arms' table holding
 * the stances), else -1. ADVANCE 1 (the view model's draw, aw_hand_models.c) steps the clock to the client's time; 0
 * (the server's hands, aw_hands.c hands_down, which then sends the arms) only asks. NULL in fixtures without it. */
extern int (*aw_hand_were_sneak)(int advance);
/* HELD-LIGHT-NOT-IN-HAND-65: aw_view.c installs it (aw_torch.c AW_HeldLightDown): not 0 while nothing is readied and an
 * equipped light is held in the left hand; AW_HandModelsApply then draws the light stance alone (the hands down), never a
 * weapon. NULL in fixtures without it. */
extern int (*aw_hand_light_down)(void);
/* The weapon stances (AW_HandStance) a carried light is held beside: one-handed (1h), thrown (1t) and a lockpick or
 * probe (PICKPROBE-HELD-MODEL-70: not a TwoHanded type); the two-handed stances, the bow and the crossbow put it away
 * (OpenMW 0.51 updateCarriedLeftVisible: the TwoHanded weapon types, read not copied). Pure. */
int AW_HandStanceOneHanded(int stance);
/* The first-person hand clips (FIRST-PERSON-HANDS-IN-C-54): the builder writes them to gfx/hand-anims.txt in the image
 * (tools/hand_metadata.py hand_table; read by aw_hands.c), never into a map's worldspawn or the QuakeC, so a change to the hands rebuilds
 * the image only. Text: "AWHA1", then "clip NAME FIRST COUNT DURATION" for idle, draw, lower and punch (frames of the
 * hand model, seconds). The hand state machine (draw, idle, punch, lower; the torch) runs in C (AW_HandsTick) on the
 * player's QuakeC fields aw_hand_state, aw_hand_goal, aw_hand_started, aw_torch, aw_attack_latched. */
enum {AW_HAND_IDLE,AW_HAND_DRAW,AW_HAND_LOWER,AW_HAND_PUNCH,AW_HAND_CLIPS};
#define AW_HAND_TABLE_PATH "gfx/hand-anims.txt"
typedef struct {int first[AW_HAND_CLIPS],count[AW_HAND_CLIPS];float duration[AW_HAND_CLIPS];} aw_hand_table_t;
/* 1 and OUT filled when TEXT is a complete table (every clip once, 1..64 frames, 0 < duration <= 60 s). Pure. */
int AW_HandTableParse(const char *text,aw_hand_table_t *out);
/* The frame of a clip ELAPSED seconds in (the QuakeC contract: first + floor(elapsed x count / duration)). Pure. */
int AW_HandClipFrame(const aw_hand_table_t *t,int clip,float elapsed);
/* PLAYER-CASTING-59: the seconds from a cast's start to the spell's release: the attack clip's frame
 * AW_HAND_CAST_RELEASE_FRAME (the frame AW_HandClipFrame reaches first at that time). Pure. */
float AW_HandCastRelease(const aw_hand_table_t *t);
/* The image's table's AW_HandCastRelease, FALLBACK when the image has none. */
float AW_HandCastReleaseNow(float fallback);
int AW_HandTableReady(void);
/* The table is read again at the next use (tests; aw_hands.c). */
void AW_HandTableReset(void);
/* A clip's duration from the image's table, FALLBACK when the image has none. */
float AW_HandDuration(int clip,float fallback);
/* Once a frame after the server frame: the hands' state machine (impulse 202, the attack button, the clips). */
void AW_HandsTick(void);
/* FP-WEAPON-SWAY-61: 1 = Morrowind stiff (aw_fp_sway 2): the ready hands hold the idle's first frame (aw_hands.c;
 * view.c sets it from the setting) */
extern int aw_fp_stiff;
/* READY-MAGIC-SHOWS-WEAPON-65 (aw_hands.c): the player's magic is readied (R; aw_cast.c reads and sets it). The
 * weapon key and the magic key are exclusive stances: AW_HandReadyPress changes the hands' goal and the magic flag
 * for one press; AW_HandShowsWeapon = the drawn weapon is shown (the weapon stance only). Pure. */
enum {AW_READY_WEAPON_KEY,AW_READY_MAGIC_KEY};
extern int aw_magic_readied;
void AW_HandReadyPress(int key,int *goal,int *magic);
int AW_HandShowsWeapon(int goal,int magic);
/* DBG-READY-STANCE-73: every press of F or R that AW_HandReadyPress takes is counted (who changed the stance: a press
 * the stance lines did not ask for is the player's); AW_HandsTick hands the stance on once the hands are still and it
 * changed: AW_HAND_SETTLED_DOWN (down, not wanted), READY (up with the weapon or the fists), MAGIC (up with the
 * magic). One compare a frame; the hook is aw_fight.c's stance lines (NULL in the fixtures). */
enum {AW_HAND_SETTLED_DOWN=1,AW_HAND_SETTLED_READY,AW_HAND_SETTLED_MAGIC};
extern unsigned long aw_hand_presses;
extern void (*aw_hand_stance_note)(int settled);
/* PICKPROBE-HELD-MODEL-70: one press of KEY (AW_HandReadyPress) that also asks for the right hand's item sound when the
 * press takes the weapon stance (aw_hands_item_sound(1): the item's up sound) or leaves it (0: its down sound); the
 * weapon key's (aw_hands.c) and the magic key's (aw_cast.c) presses go through it. The hook: aw_mwhost.c (a weapon's, a
 * lockpick's or a probe's sound, nothing for the fists or in werewolf form); NULL in the fixtures. */
extern void (*aw_hands_item_sound)(int up);
void AW_HandReadyKey(int key,int *goal,int *magic);
/* READY-MAGIC-SHOWS-WEAPON-65 (v0.0.66; decided for the project, 14 November 2026: readying magic shows the open hands
 * whatever is equipped): the first-person arms drawn (aw_hand_models.c AW_HandModelsApply), by priority. MAGIC ready:
 * the spell stance (the original's open palms, idlespell), whatever the weapon, the carried torch, a held light or the
 * shield; then the lit TORCH's arms, a held LIGHT's stance, and AW_HAND_VIEW_HANDS: the drawn weapon's stance or the bare
 * hands (the fists of hand to hand). As the original (OpenMW 0.51, read not copied: the spell is a two-handed draw
 * state, mwworld/store.cpp's weapon types, and a two-handed draw hides the carried-left item, the torch, a light or the
 * shield, npcanimation.cpp updateCarriedLeftVisible). Before, the lit torch and a held light came first, so with
 * either in the left hand R showed the right hand's fist (v0.0.66-dev1). Pure. */
enum {AW_HAND_VIEW_HANDS,AW_HAND_VIEW_SPELL,AW_HAND_VIEW_TORCH,AW_HAND_VIEW_LIGHT};
int AW_HandView(int magic,int torch,int light);
/* 1 while the left hand's torch, light or shield is carried visibly: 0 (put away, no light cast) while MAGIC is ready,
 * back when the weapon is readied or the magic lowered (aw_torch.c aw_torch_put_away, the guard, the third-person
 * body). Pure. */
int AW_HandCarriesLeft(int magic);
/* aw_view.c installs it: 1 while the equipped weapon must not be drawn in first person (the spell stance). */
extern int (*aw_hand_weapon_hidden)(void);
int AW_HandModelsDecode(const unsigned char *data,int size);
void AW_HandModelsLoad(void);
void AW_HandModelsReset(void);
/* Returns one only after selecting a complete, validated appearance. */
int AW_HandModelsApply(void);
#endif
