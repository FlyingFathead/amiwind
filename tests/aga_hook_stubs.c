/* SPDX-License-Identifier: GPL-2.0-or-later
 * Weak stand-ins for engine modules that many native fixtures do not link:
 * the quick character screen (aw_quickchar.c), the test harness channels
 * (aw_testbox.c) and the partial-area notice (aw_miniwind.c). A fixture that
 * links the real module gets the real functions (strong symbols win); every
 * other fixture sees "not active / not present", which is what a normal game
 * without those features does. tests/test_aga_native_source.py adds this file
 * to every native compile. */
#include "quakedef.h"
#include "aw_miniwind.h"
#include "aw_quickchar.h"
#include "aw_testbox.h"
#include "aw_weather.h"
#include "aw_skel.h"
#include "aw_skel16.h"
#include "aw_torch.h"
#define WEAK __attribute__((weak))
WEAK int AW_QuickCharActive(void){return 0;}
/* CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: the class step's engine glue (aw_character.c holds it; aw_intro.c and aw_levelup.c
 * set it): a fixture with the setter and without aw_character.c gets these; the officer's stop of a question's line
 * (snd_dma.c S_StopSound) is nothing without the sound system */
WEAK int (*aw_chargen_voice)(const char *stem);
WEAK void (*aw_chargen_voice_stop)(void);
WEAK int (*aw_chargen_class_art)(const char *id,int x,int y);
WEAK void S_StopSound(int entnum,int entchannel){(void)entnum;(void)entchannel;}
/* UI-CLICK-SOUND-TOGGLE-73: the menus' click sound switch (aw_ui.c): a fixture without aw_ui.c has it on, the default;
 * a fixture that turns it defines its own */
WEAK int AW_UIClickSound(void){return 1;}
/* UI-NO-SHARED-LAYOUT-67: the layout check's recorder (aw_layout.c): a fixture without it records nothing */
#include "aw_layout.h"
WEAK aw_layout_record_t *AW_LayoutRecording=0;
WEAK void AW_LayoutRecord(int kind,int x,int y,int w,int h,const char *label){(void)kind;(void)x;(void)y;(void)w;(void)h;(void)label;}
/* DBG-SCREEN-REPORT-73: the screen report's after-frame hook (aw_screen.c defines it, host.c calls it): a fixture that
 * links host.c without aw_screen.c wants no report (NULL) */
WEAK void (*aw_screen_after_frame)(void);
/* CREATURE-RACER-BODY-ABOVE-POSITION-69: a creature's own aim box and contact height (aw_actor_clip.c): a fixture without
 * it aims every actor in the box it was given */
#include "aw_actor_clip.h"
WEAK int AW_CreatureOwnBox(const edict_t *e,float mins[3],float maxs[3]){(void)e;(void)mins;(void)maxs;return 0;}
WEAK float AW_CreatureContactHeight(const edict_t *e){return e->v.maxs[2]-e->v.mins[2];}
/* CREATURE-SCALE-NOT-HELD-66: a creature record's own scale (aw_actor_clip.c, declared where it is called): a fixture
 * without it draws every actor at its reference's scale, places held items on the unscaled tag rows, and a new box, a
 * script's SetScale or a cleared edict changes nothing there */
float AW_ActorRecordScale(const edict_t *e);
float AW_ActorDrawnScale(const edict_t *e);
void AW_ActorClipClear(edict_t *e);
WEAK float AW_ActorRecordScale(const edict_t *e){(void)e;return 1;}
WEAK float AW_ActorDrawnScale(const edict_t *e){(void)e;return 1;}
WEAK void AW_ActorClipClear(edict_t *e){(void)e;}
WEAK void AW_ActorClipSet(edict_t *e){(void)e;}
/* PLAYER-MELEE-MISSES-LOW-CREATURE-73: the exact melee target (aw_scene.c): a fixture without the scene finds none there,
 * so the player's blow goes on to the view's ray (AW_NPCTargetReach, its own stub) as before */
WEAK edict_t *AW_NPCMeleeTarget(edict_t *p,float drop,float limit,float reach,float angle_z,int (*dead)(edict_t *e),
                                float *near_hit,int large){
    (void)large;(void)p;(void)drop;(void)limit;(void)reach;(void)angle_z;(void)dead;if(near_hit)*near_hit=-1;return NULL;}
/* DBG-TRAVEL-SERVICE-75: the key handler (keys.c), which dbg travel (aw_scene.c travel_press) presses the travel menu's
 * keys through: a fixture with the scene and without keys.c presses nothing (tests/aga_scene_test.c gives the menu the
 * key, as keys.c does) */
WEAK void Key_Event(int key,qboolean down){(void)key;(void)down;}
/* REST-BED-RENT-GLOBAL-NOT-READ-75, OWNED-FACTION-RANK-GLOBAL-IGNORED-67: a script global by its name (aw_mwhost.c):
 * a fixture without the script host has none (the callers read the game state's named value then) */
WEAK int AW_MwscriptGlobalNamed(const char *name,int32_t *value){(void)name;(void)value;return 0;}
/* HUD-TEXTS-OVERLAP-67: the frame's one focus (aw_scene.c): a fixture without the scene has none */
#include "aw_activate.h"
WEAK aw_focus_aim_t aw_focus_last={-1,-1,-1,-1,-1};
WEAK int AW_SceneFocusKind(void){return AW_FOCUS_NONE;}
/* PICKUP-NAME-ONLY-BOX-67: aw_ui.c words a pick-up ("Picked up 3 Bottle."); a fixture without aw_ui.c gets the name in
 * its own notice stand-in, as before (tests/aga_ui_layout_test.c checks the wording) */
#pragma weak AW_UIPickupNotice   /* a fixture with neither (built without --gc-sections) links too */
WEAK void AW_UIPickupTaken(const char *name,int count,double duration){
    (void)count;if(AW_UIPickupNotice)AW_UIPickupNotice(name,duration);
}
/* DROP-NAME-ONLY-BOX-78: the drop's line the same way (aw_ui.c "Dropped NAME."; tests/aga_ui_layout_test.c) */
WEAK void AW_UIDropped(const char *name,int count,double duration){
    (void)count;if(AW_UIPickupNotice)AW_UIPickupNotice(name,duration);
}
/* TAKEN-LIGHT-FLAME-61: the effect links' users (aw_guard_torch.c, aw_lamps.c, chim/chim_chunks.c) and their source
 * (aw_inventory.c): a fixture without them has no exterior placement to hide and no link to apply. */
WEAK void AW_StaticFlameLink(model_t *world,int ordinal,unsigned reference){(void)world;(void)ordinal;(void)reference;}
WEAK void AW_LampLink(unsigned row,unsigned reference){(void)row;(void)reference;}
WEAK int ChimChunks_GonePid(unsigned pid,int gone){(void)pid;(void)gone;return 0;}
WEAK int AW_AreaEffectHide(unsigned reference,int hide){(void)reference;(void)hide;return 0;}
WEAK void AW_AreaEffectsApply(void){}
/* NIGHT-EYE-DETECT-NO-EFFECT-71: the player's Night Eye light (r_light.c owns it, aw_sky.h; r_main.c, r_misc.c, r_surf.c
 * and aw_cast.c read or set it): a fixture that links r_main.c without r_light.c has none */
WEAK int r_night_eye,aw_night_eye_light;
/* CHIM-GONE-LIST-64-CAP-68: chim/chim_chunks.c's hook for a window's joined frame (aw_inventory.c sets it) */
WEAK void (*chim_slot_joined)(void);
/* The crime rules (aw_crime.c, CRIME-59): dbg kill crime (aw_companion.c) asks them; a fixture without them: no crime. */
struct edict_s;
WEAK int AW_CrimeCanCommit(struct edict_s *victim){(void)victim;return 0;}
/* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: the werewolf form's refusal (aw_crime.c), asked by every use route (aw_inventory.c,
 * aw_corpse.c, aw_scene.c, aw_wait.c, aw_cast.c, pr_cmds.c): a fixture without it has no werewolf, nothing refused */
WEAK int AW_CrimeWerewolfRefuse(const char *what){(void)what;return 0;}
WEAK int AW_CrimeKilled(struct edict_s *victim,int can_commit){(void)victim;(void)can_commit;return 0;}
/* The game clock (aw_clock.c): the travel services move it by a ride's hours (aw_scene.c travel_ride). */
WEAK int AW_ClockAdvance(int milliseconds){(void)milliseconds;return 0;}
/* TRANSACTIONS-AS-ORIGINAL-75: a paid ride's hours slept (aw_wait.c AW_RestPass), the conversation's barter offer on
 * the fares (aw_dialwin.c AW_DialTravelOffers: none here, the fares kept) and the followers who come along (aw_mwhost.c
 * defines the pointer, aw_ambient.c sets it): a fixture without those modules rests nothing and has no company */
WEAK void AW_RestPass(int hours,int sleeping){(void)hours;(void)sleeping;}
WEAK int AW_DialTravelOffers(const struct edict_s *e,int *fares,int count){(void)e;(void)fares;(void)count;return 0;}
WEAK int (*aw_mwscript_followers)(struct edict_s *player,struct edict_s **out,int max);
/* TRANSACTIONS-AS-ORIGINAL-75: the speakers' gold (aw_mwhost.c AW_MwscriptMerchant*): a fixture without the host
 * keeps none and every merchant can pay */
WEAK int AW_MwscriptMerchantRestock(const char *record,unsigned long reference,int barters){(void)record;(void)reference;(void)barters;return 0;}
WEAK int AW_MwscriptMerchantGold(const char *record,unsigned long reference){(void)record;(void)reference;return 0x7FFFFFFF;}
WEAK int AW_MwscriptMerchantPaid(const char *record,unsigned long reference,int delta){(void)record;(void)reference;(void)delta;return 1;}
/* the stolen things offered back to their owner (aw_mwhost.c; TRANSACTIONS-AS-ORIGINAL-75): none here */
#include "aw_dial.h"
WEAK int AW_MwscriptStolenFrom(const char *record,unsigned long reference,const char *id){(void)record;(void)reference;(void)id;return 0;}
WEAK int AW_MwscriptConfiscate(const char *record,unsigned long reference,const aw_dial_ware_t *w,int count){
    (void)record;(void)reference;(void)w;(void)count;return 0;}
WEAK int AW_MwscriptGiveSpeakerGold(const char *record,unsigned long reference,int gold){(void)record;(void)reference;(void)gold;return 1;}
/* the speaker's own gold read for dbg autodialogue's persuasion lines (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): not known */
WEAK int AW_MwscriptSpeakerGold(const char *record,unsigned long reference){(void)record;(void)reference;return -1;}
/* The owned-item crosshair cue (view.c defines it; aw_harvest_runtime.c sets it). */
WEAK int (*aw_crosshair_owned)(void);
/* The inventory window's armour rating (aw_worldui.c defines it; aw_combat.c sets it, INVENTORY-NO-ARMOR-RATING-61). */
WEAK float (*aw_worldui_armor_rating)(void);
/* What took the player's health last (aw_interact.c defines it; aw_combat.c sets it,
 * ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77). */
WEAK const char *(*aw_combat_last_hurt)(float *ago);
/* The inventory picture: still by default (aw_view.c); fixtures time it with a frozen clock. */
WEAK int AW_ViewInventoryLive(void){return 0;}
WEAK double Sys_FloatTime(void){return 0;}
WEAK int AW_QuickCharKey(int key){(void)key;return 0;}
WEAK void AW_QuickCharDraw(void){}
WEAK void AW_QuickCharTick(void){}
WEAK int AW_QuickCharOpen(int pages,aw_quickchar_done_t on_done){(void)pages;(void)on_done;return 0;}
WEAK int AW_QuickCharScripted(void){return 0;}
WEAK int AW_SkipCensus(void){return 0;}
WEAK void AW_QuickCharInit(void){}
WEAK int AW_TestBootExec(void){return 0;}
WEAK int AW_TestBootSkipLogo(void){return 0;}
WEAK void AW_TestBoxFrame(void){}
WEAK void AW_TestPollFrame(void){}
WEAK void AW_TestBoxPrint(const char *text){(void)text;}
WEAK void AW_TestBoxInit(void){}
/* DEBUG-TEXT-STREAM-SWITCH-73: console.c asks whether a mailbox command's reply is being captured (aw_testbox.c) */
int AW_TestBoxCapturing(void);
WEAK int AW_TestBoxCapturing(void){return 0;}
WEAK int AW_MiniwindActive(void){return 0;}
WEAK const aw_miniwind_t *AW_Miniwind(void){static aw_miniwind_t none;return &none;}
WEAK int AW_MenuHeaderLines(const char *text,int width,char lines[2][AW_MINIWIND_HEADER]){
    (void)text;(void)width;lines[0][0]=lines[1][0]=0;return 0;
}
/* Demo playback's CHIM hook (aw_scenery.c): fixtures linking cl_parse.c without aw_scenery.c. */
WEAK void (*aw_demo_map_begin)(void);
/* TREES-DEPTH-56: the eye's sight (aw_scenery.c), set by aw_scene.c's harvest wrappers: fixtures linking aw_scene.c without
 * aw_scenery.c; and CHIM's sight clip (chim/chim_room.c): fixtures linking aw_scenery.c without the CHIM files. */
WEAK int aw_sight;
WEAK void (*aw_chim_sight_clip)(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,trace_t *best);
/* The map load step (snd_dma.c, AUDIO-LOAD-29): fixtures linking sv_main.c or cl_parse.c without snd_dma.c. */
WEAK const char *aw_load_phase = "";
WEAK void S_LoadingMark(void) {}
/* The music's dry count (aw_music.c): fixtures linking snd_dma.c without aw_music.c (its load meter reads it). */
WEAK unsigned long AW_MusicSilentSpans(void) {return 0;}
WEAK void AW_MusicLoadPump(void) {}
/* Region weather (aw_weather.c): fixtures linking r_sky.c without it see no weather table, so the
 * clear sky every earlier sky contract was written against (SKY-REDMOUNTAIN-BLUE-44). */
WEAK void AW_WeatherInit(void) {}
WEAK int AW_WeatherFrame(int days,int milliseconds,aw_weather_blend_t *out){(void)days;(void)milliseconds;(void)out;return 0;}
/* The interior fog ramp (r_sky.c, INTERIOR-FOG-UNUSED-51): fixtures linking aw_fog.c without r_sky.c draw no interior fog. */
WEAK const unsigned char *R_InteriorFogColours(int r,int g,int b){(void)r;(void)g;(void)b;return 0;}
/* The combat layer's death hook (aw_combat.c, COMBAT-PACK-SLOTS-57): fixtures linking aw_actors.c without it. */
WEAK void (*aw_combat_actor_died)(struct edict_s *e);
/* and its first-think hook (aw_combat.c AW_CombatEngage, GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74) */
WEAK void (*aw_combat_actor_stand)(struct edict_s *e);
/* A fight's state (aw_combat.c): the use key's box of a body asks it (aw_scene.c, FOCUS-NPC-OVERRIDES-ITEM-62);
 * fixtures without the fights have no body */
WEAK int AW_CombatSlotState(edict_t *e,float *health){(void)e;if(health)*health=0;return 0;}
/* The sky haze level (aw_fog.c, FOG-SKY-UNFOGGED-57): fixtures linking r_sky.c without aw_fog.c see no haze. */
WEAK int AW_SkyHazeNow(void) {return 0;}
/* The room's red tint floor flag (aw_fog.c, RED-TINT-FLOOR-ALL-ROOMS-72): fixtures linking r_sky.c without aw_fog.c are
 * in no listed room, so the red tint uses the plain light rows. */
WEAK int AW_RoomRedTintFloor(void) {return 0;}
/* The scripts' moon colour (aw_story.c, MWSCRIPT-GAPS-63): fixtures linking r_sky.c without it see a white Secunda. */
WEAK int AW_MoonRed(void) {return 0;}
/* The weather's land light (WEATHER-AMBIENT-SUN-UNUSED-51): never reached without a weather (key 0). */
WEAK int AW_WeatherLightOn(void) {return 1;}
WEAK int AW_WeatherMountainLevel(void) {return 0;}
/* The weather's fog depth and cloud speed (SOL-WEATHER-SKY-SNOW-68): Clear's without the weather module (r_sky.c) or
 * without the sky (aw_fog.c): the fog table and the clouds of before. */
WEAK int AW_WeatherFogScaleAt(int a,int b,int mix) {(void)a;(void)b;(void)mix;return AW_WEATHER_FOG_CLEAR;}
WEAK int AW_WeatherCloudPercentNow(void) {return 100;}
WEAK int R_SkyWeatherFogScale(void) {return AW_WEATHER_FOG_CLEAR;}
/* The falling weather and the mesh smoke (aw_atmos.c, WEATHER-RAIN, MESH-PARTICLE-EMITTERS): nothing without it. */
WEAK void AW_AtmosInit(void) {}
WEAK void AW_AtmosUpdate(void) {}
/* The effect parts of skeletal actors (aw_actorfx.c, HEART-OF-LORKHAN-LOOK-62): none without it. */
#include "aw_actorfx.h"
WEAK void AW_ActorFxInit(void) {}
WEAK void AW_ActorFxUpdate(void) {}
WEAK int AW_WeatherFalling(int *strength) {if(strength)*strength=0;return 0;}
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69 (aw_guard_torch.c's carried lights): the weather lets them out without the weather
 * module (the clear sky's), and no actor carries a light without aw_items.c's engine part (the player's cell without
 * aw_hud.c: AW_HudPlayerCell below) */
WEAK int AW_WeatherTorchesNow(void) {return 1;}
WEAK int AW_ItemsCarriedLight(int edict,float flames[AW_HELD_FLAMES][7],int *count,float *scale,int *flicker)
    {(void)edict;(void)flames;*count=0;*scale=1;*flicker=1;return 0;}
WEAK void AW_ItemsCarriedCounts(unsigned long counts[9]) {int k;for(k=0;k<9;k++)counts[k]=0;}
/* Flame light flicker (aw_torch.c): steady without it. */
WEAK float AW_LightFlicker(unsigned seed) {(void)seed;return 1;}
/* The storm at the player (ACTOR-STORM-POSE-51): none without the weather module. */
WEAK int AW_WeatherStorm(float dir[2]) {(void)dir;return 0;}
WEAK int AW_WeatherFacesStorm(float yaw,const float dir[2]) {(void)yaw;(void)dir;return 0;}
WEAK void AW_WeatherLightTone(const aw_weather_blend_t *blend,int a,int b,int mix,int *tone)
{(void)blend;(void)a;(void)b;(void)mix;tone[0]=tone[1]=tone[2]=256;}
/* The animation kit console (aw_animkit.c): nothing to drive in fixtures without it. */
WEAK void AW_AnimKitTick(void) {}
WEAK void AW_AnimKitInit(void) {}
/* DemoWind (aw_demowind.c): never on in fixtures. */
WEAK void AW_DemoWindInit(void) {}
WEAK void AW_DemoWindDraw(void) {}
WEAK int AW_DemoWindActive(void) {return 0;}
WEAK int AW_DemoWindKey(int key,int down) {(void)key;(void)down;return 0;}
/* The Halloween scene (aw_halloween.c): nothing runs in fixtures without it. */
WEAK void AW_HalloweenInit(void) {}
WEAK void AW_HalloweenTick(void) {}
WEAK void AW_HalloweenDraw(void) {}
WEAK int AW_HalloweenCamera(float origin[3],float angles[3]) {(void)origin;(void)angles;return 0;}

/* Inventory dependencies are inactive only in fixtures which omit that module.
 * Dedicated inventory fixtures link its real rules/UI/decoder instead. */
#include "aw_inventory.h"
WEAK int AW_InventoryActive(void){return 0;}
WEAK void AW_InventoryInit(void){}
WEAK int AW_InventoryBootstrap(void){return 0;}
WEAK int AW_InventoryEquippedItem(int slot,aw_inventory_item_t *out){(void)slot;(void)out;return 0;}
WEAK int AW_InventoryRead(const char *id,aw_inventory_item_t *out){(void)id;(void)out;return 0;}
/* ARENA-LOADOUT-WEAPON-LOST-78 (aw_inventory.c): no loadout, the character's own hands */
WEAK void AW_InventoryLoadout(const char *name){(void)name;}
WEAK void AW_CombatWorldLoadout(void){}   /* aw_combat.c: no practice loadout to give back after the Arena */
WEAK int AW_ArenaActive(void){return 0;}   /* aw_arena.c: no Arena visit */
WEAK int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out){return AW_InventoryEquippedItem(slot,out);}
WEAK int AW_InventoryLoadoutOn(void){return 0;}
WEAK int AW_InventoryCanEquip(const aw_inventory_item_t *item){(void)item;return 0;}
WEAK int AW_InventoryEquipped(const aw_state_t *state,const char *id){(void)state;(void)id;return 0;}
WEAK int AW_InventoryEquip(aw_state_t *state,const aw_inventory_item_t *item){(void)state;(void)item;return 0;}
WEAK int AW_InventoryUnequip(aw_state_t *state,const char *id){(void)state;(void)id;return 0;}
WEAK int AW_InventoryDropHere(const aw_inventory_item_t *item,int32_t count){(void)item;(void)count;return 0;}
WEAK int AW_InventoryUse(void){return 0;}
WEAK const char *AW_InventoryHint(void){return NULL;}
WEAK float AW_InventoryAimDistance(void){return -1;}   /* FOCUS-NPC-OVERRIDES-ITEM-62: no item aimed at */
WEAK int AW_PlacedAimHolds(float distance){(void)distance;return 0;}   /* PLANT-BOX-AIM-69: no box aimed at */
int AW_PlacedAimNamed(void);
WEAK int AW_PlacedAimNamed(void){return 0;}   /* NAMED-ACTIVATOR-FOCUS-66: no named activator aimed at */
WEAK int (*aw_inventory_allowed)(void);   /* PRISON-SHIP-ITEMS-TAKEABLE-65: NULL, allowed (aw_inventory.c defines it) */
/* LOOT-WINDOW-GAME-NOT-PAUSED-72: the container window's open hook (aw_scene.c defines it, aw_cstrip.c sets it), which
 * aw_ui.c's one rule asks: NULL, no container window, in fixtures without them */
WEAK int (*aw_cstrip_open_now)(void);
/* SHIP-PROMPTS-WORLD-NOT-HELD-72: the ship's name entry and movement box (aw_intro.c), which the same rule asks: no
 * ship window in fixtures without the opening */
WEAK int AW_IntroPromptActive(void){return 0;}
/* NPC-CONVERSATION-FACING-23: the turn toward a point (aw_nav.c), which aw_intro.c's speaker asks: no turn in fixtures
 * that link the intro adapter without the walks */
WEAK int AW_ActorTurnToward(edict_t *actor,const vec3_t target,float rate,double dt){(void)actor;(void)target;(void)rate;(void)dt;return 0;}
WEAK int AW_InventoryFocus(const char **name,char *weight_line,char *value_line,int line_size,int *owned){(void)name;(void)weight_line;(void)value_line;(void)line_size;(void)owned;return 0;}
WEAK float AW_ActivateDistance(void){return 48;}
/* TELEKINESIS-EFFECT-73: aw_scene.c gives the items' module the reach the effect adds (aw_inventory.c in the engine) */
WEAK void AW_InventoryReachExtra(float extra){(void)extra;}
WEAK int AW_ConsoleWidth(void){return 38;}   /* aw_console.c: dbg give weapons lines its table up to it */
WEAK int AW_MoveSneaking(void){return 0;}   /* aw_move.c (SNEAK-58): the HUD's sneak indicator asks it */
/* aw_move.c (PLAYER-SNEAK-NOT-HELD-69): the sneak key's press (cl_input.c) and the toggled state (aw_loadfail.c's reset) */
WEAK void AW_MoveSneakPress(void){}
WEAK int AW_MoveSneakOn(void){return 0;}
WEAK void AW_MoveSneakSet(int on){(void)on;}
/* aw_move.c (DBG-INTERACT-PLACE-POINT-CROUCH-74): the drawn eye's drop while sneaking, which the focus asks */
WEAK float AW_MoveEyeDrop(const struct edict_s *p){(void)p;return 0;}
WEAK float (*aw_view_sneak)(void);   /* view.c's hook (SNEAK-58), for fixtures with aw_move.c and no view.c */
/* WATER-WALKING-NOT-ON-SURFACE-68: aw_walk.c's Water Walking hook and aw_combat.c's effect hook, which aw_move.c sets
 * and asks, for fixtures with aw_move.c and neither of them (NULL: no hook) */
WEAK float (*aw_walk_water_walking)(struct edict_s *p);
WEAK float (*aw_combat_effect_magnitude)(struct edict_s *actor,int effect);
/* WATER-WALKING-DEEP-CAST-NOT-REFUSED-68: aw_walk.c's cast check, which aw_mwhost.c's spell landing asks, for fixtures
 * with aw_mwhost.c and no aw_walk.c: every cast may land, as before the check */
int AW_WaterWalkCastable(struct edict_s *e);
WEAK int AW_WaterWalkCastable(struct edict_s *e){(void)e;return 1;}
/* STORM-WALK-NOT-SLOWED-68: aw_walk.c's hook for the storm's wind on an actor's step, which aw_move.c sets, for fixtures
 * with aw_move.c and no aw_walk.c (NULL: no hook) */
WEAK float (*aw_walk_storm_factor)(const float *move);
WEAK int AW_ItemPrompt(char *line,int size,int *steal){(void)line;(void)size;if(steal)*steal=0;return 0;}
/* PLANT-PICK-DIRECT-DEFAULT-69: aw_inventory.c's aimed plant for the AmiWind pick (aw_scene.c draws its line): none */
const char *AW_PlacedPlantHint(int *owned);
WEAK const char *AW_PlacedPlantHint(int *owned){if(owned)*owned=0;return NULL;}
WEAK void AW_ConsoleCharacterRed(int x,int y,int c,int red){(void)x;(void)y;(void)c;(void)red;}
WEAK int AW_PlacedFocus(const char **name,char *weight_line,char *value_line,int line_size,int *owned){(void)name;(void)weight_line;(void)value_line;(void)line_size;(void)owned;return 0;}
/* FOCUS-BOX-NO-TRAPPED-WORD-75: aw_inventory.c's lock and trap of AW_PlacedFocus's last container and their status
 * line (aw_scene.c AW_SceneDraw): none */
int AW_PlacedFocusState(int *level);
WEAK int AW_PlacedFocusState(int *level){if(level)*level=0;return 0;}
int AW_FocusStateLine(int flags,int level,char *line,int size);
WEAK int AW_FocusStateLine(int flags,int level,char *line,int size){(void)flags;(void)level;(void)size;if(line)line[0]=0;return 0;}
/* DOOR-TRAPS-NOT-SPRUNG-55: aw_inventory.c's lines of a door's box (aw_scene.c AW_SceneDraw): none without it */
/* PROMPT-KEYS-BOUND-75: aw_textdef.c's key names for the prompts (aw_inventory.c, aw_scene.c, aw_corpse.c,
 * aw_opening.c, aw_reader.c, aw_cstrip.c, aw_statswin.c, aw_worldui.c, aw_character.c, aw_savemenu.c, aw_security.c):
 * without it the default keys of config/keymaps.cfg (the real ones: tests/aga_worldui_test.c) */
const char *AW_TextKeyName(int keynum,char *name,int size);
const char *AW_TextKeyLabel(const char *command,char *name,int size);
int AW_TextUsePrompt(const char *word,char *out,int size);
WEAK const char *AW_TextKeyName(int keynum,char *name,int size){
    if(!name || size<1)return "";
    if(keynum==K_TAB)snprintf(name,(size_t)size,"Tab");
    else if(keynum==K_ENTER)snprintf(name,(size_t)size,"Enter");
    else if(keynum==K_ESCAPE)snprintf(name,(size_t)size,"Escape");
    else if(keynum>='a' && keynum<='z')snprintf(name,(size_t)size,"%c",keynum-'a'+'A');
    else if(keynum>32 && keynum<127)snprintf(name,(size_t)size,"%c",keynum);
    else name[0]=0;
    return name;
}
WEAK const char *AW_TextKeyLabel(const char *command,char *name,int size){
    static const char *const keys[][2]={{"+aw_use","E"},{"+attack","Mouse1"},{"aw_inventory","I"},{"aw_stats","P"},
                                        {"aw_worldmap","M"},{"aw_journal","J"}};
    int i;
    if(!command || !name || size<2)return NULL;
    for(i=0;i<(int)(sizeof(keys)/sizeof(keys[0]));i++)
        if(!strcmp(command,keys[i][0])){snprintf(name,(size_t)size,"%s",keys[i][1]);return name;}
    return NULL;
}
int AW_TextKeyIs(int keynum,const char *command);
WEAK int AW_TextKeyIs(int keynum,const char *command){(void)keynum;(void)command;return 0;}
WEAK int AW_TextUsePrompt(const char *word,char *out,int size){
    if(!out || size<1)return 0;
    out[0]=0;
    if(!word || !*word || 3+strlen(word)>=(size_t)size)return 0;
    snprintf(out,(size_t)size,"E: %s",word);return 1;
}
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76 / CORPSE-DISPOSE-MISSING-65: what the loot window (aw_cstrip.c) reaches besides: the
 * held keys (keys.c: Ctrl and Shift on a click), the game's words in one read of levelup/settings.txt (aw_levelup.c:
 * none here, the strip's own English) and the world UI's count box over the strip (aw_worldui.c: none opens, so a stack
 * moves one at once as before). Fixtures that link the real modules, or define their own, keep theirs
 * (tests/aga_loot_window_test.c plays the box). */
WEAK qboolean keydown[256];
int AW_LevelupGameRead(const char *const *text_keys,int ntexts,char *texts,int text_size,
                       const char *const *value_names,int nvalues,float *values,unsigned char *found);
WEAK int AW_LevelupGameRead(const char *const *text_keys,int ntexts,char *texts,int text_size,
                            const char *const *value_names,int nvalues,float *values,unsigned char *found){
    (void)text_keys;(void)ntexts;(void)texts;(void)text_size;(void)value_names;(void)nvalues;(void)values;(void)found;
    return -1;
}
int AW_WorldUICountBoxOver(const char *label,const char *item,int max,void (*ok)(int count));
int AW_WorldUICountBoxOverKey(int key,int x,int y);
void AW_WorldUICountBoxOverPointer(int x,int y,int held);
int AW_WorldUICountBoxOverDraw(void);
void AW_WorldUICountBoxOverClose(void);
WEAK int AW_WorldUICountBoxOver(const char *label,const char *item,int max,void (*ok)(int count)){
    (void)label;(void)item;(void)max;(void)ok;return 0;
}
WEAK int AW_WorldUICountBoxOverKey(int key,int x,int y){(void)key;(void)x;(void)y;return 0;}
WEAK void AW_WorldUICountBoxOverPointer(int x,int y,int held){(void)x;(void)y;(void)held;}
WEAK int AW_WorldUICountBoxOverDraw(void){return 0;}
WEAK void AW_WorldUICountBoxOverClose(void){}
/* LOCK-TRAP-PROMPT-WORDS-75: aw_security.c's action line of a locked or trapped lock (aw_inventory.c, aw_hinged_door.c,
 * aw_scene.c): without it no tool is readied and the use key is E, so "E: Unlock" while locked with the key carried,
 * else "E: " and the use's own word (the rules: tests/aga_security_test.c) */
int AW_SecurityLockPrompt(int locked,int trapped,int key,const char *word,char *line,int size);
WEAK int AW_SecurityLockPrompt(int locked,int trapped,int key,const char *word,char *line,int size){
    const char *s=locked && key?"Unlock":word?word:"";size_t n=strlen(s);
    (void)trapped;
    if(!line || size<1)return -1;
    if(!n || n+4>(size_t)size){line[0]=0;return -1;}
    memcpy(line,"E: ",3);memcpy(line+3,s,n+1);return locked && key?1:0;
}
int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size);
WEAK int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size){(void)flags;(void)level;(void)size;if(lock_line)lock_line[0]=0;if(trap_line)trap_line[0]=0;return 0;}
/* and aw_hinged_door.c's door state behind it (dbg door security asks it): nothing locked or trapped without it */
int AW_DoorFocus(unsigned reference,int *level);
WEAK int AW_DoorFocus(unsigned reference,int *level){(void)reference;if(level)*level=0;return 0;}
WEAK void AW_MwscriptRoomShift(float shift[3]){shift[0]=shift[1]=shift[2]=0;}
WEAK int AW_SourceToWorld(const char *name,const float *world,float *local){(void)name;(void)world;(void)local;return 0;}
/* aw_mwhost.c: the world change list's answer, which the solid boxes read (aw_barrier.c, OPENING-BARRIERS-PER-BOX-68) */
WEAK int AW_ObjectDisabled(unsigned int reference){(void)reference;return 0;}
/* DROP-REFUSED-CENSUS-ROOM-67: aw_barrier.c's answer for a drop's point path; a fixture without it has no boxes */
WEAK int AW_BarrierPointBlocked(const float *start,const float *end){(void)start;(void)end;return 0;}
/* aw_hud.c's debug HUD switch (dbg all), which the inventory window's drop reason reads: off without aw_hud.c */
WEAK int AW_DebugOverlaysEnabled(void){return 0;}
WEAK int AW_WorldToSource(const char *name,const float *local,float *world){(void)name;(void)local;(void)world;return 0;}
WEAK void AW_UIFocusBox(const char *name,const char *line2,const char *line3,int owned){(void)name;(void)line2;(void)line3;(void)owned;}
WEAK void AW_InventorySpawn(void){}
WEAK void AW_InventoryPreviewClear(void){}
WEAK void AW_ViewInventoryClear(void){}
WEAK int AW_ViewInventoryBody(model_t **model,int *frame){(void)model;(void)frame;return 0;}
WEAK int AW_ViewInventoryHeld(model_t **model,int *frame){(void)model;(void)frame;return 0;}
WEAK int AW_ViewInventoryEquipment(model_t *models[2],float origins[2][3],float angles[2][3]){(void)models;(void)origins;(void)angles;return 0;}
/* INVENTORY-PREVIEW-STALE-61: aw_worldui.c's hook, set by aw_view.c, for fixtures with aw_view.c and no world UI */
WEAK int (*aw_inventory_preview_pending)(void);
/* PLACED-PIT-AXE-NO-FOCUS-61: aw_placed aim's report (aw_inventory.c), for fixtures with aw_placed.c alone */
WEAK void AW_PlacedAimReport(void){}
/* INVENTORY-PREVIEW-BAKED-BODY-59: the assembled body's further parts (aw_view.c), and the posing of a skeletal part
 * (aw_skel.c) for fixtures that link aw_head.c without them: no assembled body, no skeletal part posed. */
/* JOURNAL-BOOK-32-QUESTS-59: the scripts' export to the world change list (aw_save_codec.c holds the pointer; set by
 * aw_mwhost.c) for fixtures that link the book without the save codec */
struct aw_ledger_s;
WEAK int (*aw_save_script_export)(struct aw_ledger_s *ledger);
WEAK int AW_ViewInventoryParts(model_t **models,int max,float scale[3]){(void)models;(void)max;(void)scale;return -1;}
WEAK void AW_SkelPose(const aw_skel_table_t *t,float frame,float world[][3][4]){(void)t;(void)frame;(void)world;}
WEAK int AW_SkelBlockHead(const unsigned char *b,long size,int nv,aw_skel_block_t *out){(void)b;(void)size;(void)nv;(void)out;return 0;}
WEAK void AW_SkelPoseVerts(const unsigned char *verts,const unsigned char *normals,int normal_stride,int n,
    float rest_scale,const float world[][3][4],const float origin[3],const float scale[3],unsigned char *out){
    (void)verts;(void)normals;(void)normal_stride;(void)n;(void)rest_scale;(void)world;(void)origin;(void)scale;(void)out;}
/* ACTOR-POSED-VERTS-16BIT-72: the 16-bit posing (aw_skel.c) and the method's setting (r_alias.c aw_pose16, 0) for
 * fixtures that link aw_head.c without them; the pool's release (r_alias.c) for fixtures with r_main.c alone; the
 * console line that does not update the screen (console.c), which the pool's grant prints inside a draw */
WEAK void AW_SkelPoseVerts16(const unsigned char *verts,const unsigned char *normals,int normal_stride,int n,
    float rest_scale,const float world[][3][4],const float origin[3],const float scale[3],aw_trivertx16_t *out){
    (void)verts;(void)normals;(void)normal_stride;(void)n;(void)rest_scale;(void)world;(void)origin;(void)scale;(void)out;}
WEAK cvar_t aw_pose16;
/* NPC-FACE-POINTS-WOBBLE-IN-IDLE-72: the rigid head's setting (r_alias.c aw_rigidhead, default 1 there; this stub holds
 * 0) for fixtures with r_main.c alone */
WEAK cvar_t aw_rigidhead;
WEAK unsigned long R_AliasPoseCacheRelease(void){return 0;}
WEAK void Con_SafePrintf(char *fmt,...){(void)fmt;}
WEAK int AW_InventoryPreviewDraw(model_t *model,int frame,int x,int y,int w,int h,float angle){(void)model;(void)frame;(void)x;(void)y;(void)w;(void)h;(void)angle;return 0;}
WEAK void AW_CombatEquipmentStore(void){}
WEAK void AW_CombatEquipmentChanged(void){}

WEAK void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;}
/* MENU-PALETTE-RED-CAST-68: the UI's palette entries (aw_ui.c skips the textures' ice ramp): every entry in fixtures
 * without aw_ui.c (the console's background colour asks it) */
int AW_UIColorUsable(int i);
WEAK int AW_UIColorUsable(int i){return i>=0 && i<256;}
/* the open window (aw_worldui.c), which aw_ui.c's palette readout names: none in fixtures without the world UI */
WEAK int AW_WorldUIActive(void){return 0;}
WEAK const char *AW_WorldUIName(void){return "";}
/* the loading screen (screen.c) and the title menu (aw_menu.c), which aw_ui.c's palette pick reads (the readout made it
 * reachable from every fixture with aw_ui.c): not loading and not the title in fixtures without them */
WEAK int AW_LoadingScreen(void){return 0;}
WEAK int AW_MenuFrontEnd(void){return 0;}
/* PAUSE-MENU-CONTINUE-CONFIRM-68: the game's own texts (aw_ui.c AW_UIGameText reads view/settings.txt) are the
 * original's English in fixtures without aw_ui.c, and the Paused caption (aw_menu_paused_caption) is on */
const char *AW_UIGameText(const char *key,const char *fallback,char *out,int size);
WEAK const char *AW_UIGameText(const char *key,const char *fallback,char *out,int size){
    (void)key;if(out && size>0){strncpy(out,fallback?fallback:"",(size_t)size-1);out[size-1]=0;}return out;}
void AW_UIGameTexts(const char *const keys[],const char *const fallbacks[],char *out,int stride,int count);
WEAK void AW_UIGameTexts(const char *const keys[],const char *const fallbacks[],char *out,int stride,int count){
    int k;(void)keys;
    for(k=0;k<count && out && stride>0;k++){strncpy(out+k*stride,fallbacks && fallbacks[k]?fallbacks[k]:"",(size_t)stride-1);out[k*stride+stride-1]=0;}}
int AW_UIPausedCaption(void);
WEAK int AW_UIPausedCaption(void){return 1;}
/* Morrowind's mouse pointer (aw_ui.c, CURSOR-MW-58): fixtures without aw_ui.c draw their window's own cursor. */
WEAK int AW_UICursor(int x,int y){(void)x;(void)y;return 0;}
WEAK void AW_UIThinBox(int x,int y,int w,int h,int lit){(void)x;(void)y;(void)w;(void)h;(void)lit;}
WEAK void AW_UIButton(int x,int y,int w,int h,const char *text,int lit,int colour){(void)x;(void)y;(void)w;(void)h;(void)text;(void)lit;(void)colour;}
WEAK void AW_UIButtonFocus(int x,int y,int w,int h,const char *text,int focused,int colour){(void)x;(void)y;(void)w;(void)h;(void)text;(void)focused;(void)colour;}
/* UI-TEXT-FIT-ALL-BOXES-73: the button with its label in the console glyphs (aw_ui.c) */
WEAK void AW_UIButtonSmall(int x,int y,int w,int h,const char *text,int lit,int colour){(void)x;(void)y;(void)w;(void)h;(void)text;(void)lit;(void)colour;}
WEAK void AW_UISmallBegin(void){}
WEAK void AW_UISmallEnd(void){}
/* aw_character.c's class page draws its skill rows with AW_UIText at one fixed line (CLASS-LIST-LAYOUT-62) */
WEAK void AW_UIText(int x,int y,const char *text,int color){(void)x;(void)y;(void)text;(void)color;}
WEAK int AW_UIWidth(const char *text){return 6*(int)strlen(text);}
/* aw_character.c's race box writes the skill bonuses in the console font beside the specials' panel
 * (CHARGEN-ABILITY-DESCRIPTIONS-65); fixtures without aw_console_glyphs.c draw nothing */
WEAK void AW_SmallStringColor(int x,int y,int width,const char *text,int color){(void)x;(void)y;(void)width;(void)text;(void)color;}
/* CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: a class question's text through the box pipeline (aw_ui.c): fixtures without it
 * measure 6 pixels a letter on 14-pixel lines and draw nothing */
WEAK int AW_UIHeight(void){return 14;}
WEAK int AW_UICenteredLinesInk(int w,const char *text,int most){
    int n=w>16?((int)strlen(text)*6+w-17)/(w-16):0;if(n>most)n=most;return n?(n-1)*14+12:0;}
WEAK void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *text,int most){(void)x;(void)y;(void)w;(void)h;(void)text;(void)most;}
/* UI-TEXT-FIT-ALL-BOXES-73: a box's text and a label in the console font (aw_msgbox.c), which the Companion Share's
 * question draws too (aw_cstrip.c); fixtures without aw_msgbox.c draw nothing */
WEAK void AW_MsgBoxSmallTextDraw(const int frame[4],const char *text,int width,int shown,int colour){(void)frame;(void)text;(void)width;(void)shown;(void)colour;}
WEAK void AW_MsgBoxSmallLabelDraw(const int rect[4],const char *label,int colour){(void)rect;(void)label;(void)colour;}
WEAK int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}

/* Lighting/renderer fixtures which omit real hand runtime have no active block.
 * Dedicated block fixtures supply strong real functions. */
WEAK int AW_HandBlockApply(void){return 0;}
WEAK int AW_HandBlockItemApply(void){return 0;}
WEAK int AW_HandWeaponItemApply(void){return 0;}
/* HELD-LIGHT-OWN-MODEL-61: a held light of its own (aw_torch.c, aw_hand_models.c, aw_guard_torch.c, aw_view.c);
 * fixtures without them hold none. */
WEAK int AW_HandLightItemApply(void){return 0;}
WEAK void AW_HeldLightDraw(void){}
WEAK const aw_held_light_t *AW_HeldLight(void){return NULL;}
WEAK const aw_held_light_t *AW_HeldLightShown(void){return NULL;}
WEAK const aw_held_light_t *AW_HeldLightCarried(void){return NULL;}
WEAK int AW_HeldLightDown(void){return 0;}   /* HELD-LIGHT-NOT-IN-HAND-65: no light held with nothing readied */
/* aw_hand_models.c's composition, for fixtures that hold aw_view.c without it (the inventory picture's held light) */
WEAK void AW_BlockCompose(const float base_origin[3],const float base_angles[3],const float tag[6],float origin[3],
                          float angles[3]){(void)base_origin;(void)base_angles;(void)tag;memset(origin,0,3*sizeof(float));
                          memset(angles,0,3*sizeof(float));}
WEAK void (*aw_torch_notice)(int lit);
WEAK int (*aw_hand_parts_left_light)(int frame);
WEAK int (*aw_hand_light_down)(void);
/* WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: the werewolf's sneak paws (aw_hand_models.c holds it, aw_hands.c asks it):
 * a fixture with aw_hands.c and without aw_hand_models.c has none */
WEAK int (*aw_hand_were_sneak)(int advance);
WEAK void AW_HeldFlameDraw(const vec3_t origin,const float shape[4],int view){(void)origin;(void)shape;(void)view;}
WEAK const aw_held_light_t *(*aw_held_light_now)(void);
WEAK int (*aw_view_held_flames)(vec3_t out[AW_HELD_FLAMES]);
WEAK int (*aw_view_held_light)(vec3_t out);
WEAK int (*aw_hand_held_light)(float origin[3],float angles[3]);
WEAK int (*aw_hand_parts_bone_tag)(int hand,float tag[6]);
/* the light test and the item tester (aw_cycleitems.c, aw_gallery.c; LIGHTTEST-MAP-67, DBG-CYCLEITEMS-67) */
WEAK void AW_CycleItemsFrame(void){}
WEAK void AW_CycleItemsDraw(void){}
WEAK void AW_CycleItemsInit(void){}
WEAK int AW_CycleItemsActive(void){return 0;}
WEAK void AW_LightTestReady(void){}
WEAK int AW_LightTestActive(void){return 0;}
WEAK int AW_GalleryLightTestEnter(void){return 0;}
WEAK void AW_GalleryLightTestLeave(void){}
WEAK void AW_GalleryLightTestCenter(void){}
WEAK int (*aw_mwscript_paused)(void);
WEAK float (*aw_view_held_gap)(int hand);
WEAK int (*aw_held_light_item)(char id[64],char model[64],int *radius,int *flags,int *torch_radius);
WEAK const char *AW_InventoryDropReason(void){return "Cannot place item here; kept.";}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72: a bound item's refusal line (aw_inventory.c), for fixtures without it: none bound */
const char *AW_InventoryBoundLine(const char *id);
WEAK const char *AW_InventoryBoundLine(const char *id){(void)id;return NULL;}
/* INVENTORY-EQUIP-HINTS-67 / SCROLL-CAST-64 / INVENTORY-ITEM-INFO-67: the inventory window's per-kind action rule
 * (aw_inventory.c), its hooks (aw_worldui.c defines them; aw_cast.c, aw_alchemy.c, aw_reader.c, aw_inventory.c set
 * them) and the item information box (aw_iteminfo.c), for fixtures that link one side without the other: no action,
 * no box. */
WEAK int AW_InventoryItemAction(const aw_inventory_item_t *it,int worn){(void)it;(void)worn;return 0;}
WEAK const char *AW_InventoryActionWord(int action){(void)action;return NULL;}
/* GEAR-DURABILITY-REPAIR-PLAY-73: an item's action words (aw_inventory.c), the plain words in fixtures without it */
const char *AW_InventoryItemActionWord(const aw_inventory_item_t *it,int action);
WEAK const char *AW_InventoryItemActionWord(const aw_inventory_item_t *it,int action){(void)it;return AW_InventoryActionWord(action);}
/* INVENTORY-APPARATUS-ALCHEMY-WORD-74: the word of what a use did (aw_inventory.c), the plain one in fixtures without it */
const char *AW_InventoryItemDoneWord(const aw_inventory_item_t *it);
WEAK const char *AW_InventoryItemDoneWord(const aw_inventory_item_t *it){(void)it;return "Used";}
WEAK int (*aw_worldui_cast)(const aw_inventory_item_t *it);
WEAK void (*aw_inventory_give_spell)(int first);   /* DBG-GIVE-SPELL-67 */
/* INVISIBILITY-NEVER-BROKEN-75: the places that end an Invisibility (aw_cast.c sets them): NULL in a fixture without
 * the file that calls it */
WEAK void (*aw_combat_invisibility_break)(struct edict_s *actor,const char *cause);
WEAK void (*aw_inventory_invisibility_break)(struct edict_s *actor,const char *cause);
WEAK void (*aw_alchemy_invisibility_break)(struct edict_s *actor,const char *cause);
WEAK void (*aw_security_invisibility_break)(struct edict_s *actor,const char *cause);
WEAK void (*aw_soulgem_invisibility_break)(struct edict_s *actor,const char *cause);
WEAK void (*aw_scene_invisibility_break)(struct edict_s *actor,const char *cause);   /* the player's activation (gamerules75) */
WEAK void (*aw_inventory_slot_emptied)(int slot,const char *id);   /* a worn item taken off (aw_inventory.c slot_clear), put on anew (gamerules75) */
#include "aw_iteminfo.h"
WEAK int (*aw_worldui_condition)(const char *id,float *condition);
/* SFX-ALL-MAPPED-73: the windows' sound player (aw_worldui.c holds it, aw_mwhost.c sets it), which the pick-up, the
 * container window, the alchemy window and the dialogue now ask: a fixture without aw_worldui.c plays nothing */
WEAK int (*aw_worldui_sound)(const char *id);
WEAK int (*aw_worldui_enchant_lines)(const aw_inventory_item_t *it,char *out,int size,short *effects,int max);
WEAK int (*aw_worldui_alchemy_lines)(const aw_inventory_item_t *it,char *out,int size);
WEAK char *(*aw_worldui_book_text)(const char *id);
WEAK int (*aw_worldui_item_picture)(const char *id,int *w,int *h,unsigned char *pixels,int max);   /* aw_icons.c sets it */
WEAK int (*aw_worldui_player_skill)(int which);                                                  /* aw_statswin.c sets it */
WEAK int (*aw_worldui_effect_icons)(const short *effects,int n,unsigned char (*out)[AW_ITEMINFO_FX_PIXELS],unsigned char *ok);   /* aw_spelllist.c sets it */
WEAK aw_iteminfo_t *AW_ItemInfoOpen(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x,const char *action){(void)it;(void)x;(void)action;return 0;}
WEAK void AW_ItemInfoClose(aw_iteminfo_t *b){(void)b;}
WEAK void AW_ItemInfoDraw(const aw_iteminfo_t *b,int mouse_x,int mouse_y){(void)b;(void)mouse_x;(void)mouse_y;}
WEAK int AW_ItemInfoKey(aw_iteminfo_t *b,int key,int mouse_x,int mouse_y,int use_key,int info_key){(void)b;(void)key;(void)mouse_x;(void)mouse_y;(void)use_key;(void)info_key;return AW_ITEMINFO_CLOSE;}
WEAK void AW_ItemInfoDrag(aw_iteminfo_t *b,int mouse_y){(void)b;(void)mouse_y;}
/* INVENTORY-HOVER-NO-ITEM-INFO-73: the inventory's tip (aw_iteminfo.c): none where aw_iteminfo.c is not linked */
WEAK aw_iteminfo_t *AW_ItemTipOpen(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x){(void)it;(void)x;return 0;}
WEAK void AW_ItemTipPlace(aw_iteminfo_t *b,int mouse_x,int mouse_y){(void)b;(void)mouse_x;(void)mouse_y;}

WEAK void AW_InventoryGrantCommand(void){}

/* The gameplay recorder (aw_recorder.c, GAME-RECORDER-61): off in fixtures without it, so every hook passes through. */
WEAK void AW_RecorderInit(void){}
WEAK int AW_RecorderActive(void){return 0;}
WEAK void AW_RecorderFrame(void){}
WEAK void AW_RecorderInput(void){}
WEAK int AW_RecorderKey(int key,int down){(void)key;(void)down;return 0;}
WEAK int AW_RecorderWaits(void){return 0;}                   /* aw_remote.c: a long recording's next part loads */
WEAK void AW_RecorderLine(const char *text){(void)text;}
/* FIGHT-FRAMES-REOPEN-MODELS-74: the model cache's frame call of the host frame (zone.c): nothing in a fixture that
 * links host.c without the cache; a fixture with zone.c has its own */
WEAK void Cache_FrameBegin(void){}
WEAK void AW_RecorderTyped(const char *line){(void)line;}   /* keys.c: a macro recording's console command */
WEAK int AW_RecorderHolds(void){return 0;}                  /* aw_ui.c: the recorder holds the world */
WEAK int AW_RecorderClock(double *t){(void)t;return 0;}     /* aw_ui.c: the world's clock is the recorder's */
/* The step executor (aw_exec.c, CONSOLE-HOST-CHANNEL-FAST-73): the remote console hands it a batch and shows its state
 * line; a fixture without it takes no batch (the file runs as plain commands) and shows no line. */
WEAK int AW_ExecFromFile(const char *text,int oversize){(void)text;(void)oversize;return 0;}
WEAK const char *AW_ExecStateLine(void){return "";}
WEAK void AW_ExecConsole(const char *text){(void)text;}  /* console.c Con_Printf: a waitfor line */
WEAK void AW_ExecFrame(void){}                           /* host.c _Host_Frame */
WEAK void AW_ExecHostError(const char *text){(void)text;}   /* host.c Host_Error */
WEAK void AW_ExecUnknown(const char *name){(void)name;}  /* cmd.c, aw_console.c: an unknown command */
WEAK void AW_RecorderMove(usercmd_t *cmd){(void)cmd;}
WEAK const char *AW_RecorderSuffix(void){return "";}
WEAK int AW_RecorderLineShown(void){return 0;}
/* the original's console commands (aw_mwhost.c, MW-CONSOLE-COMMANDS-62): no target, no line taken in fixtures */
WEAK const char *AW_MwConsoleTarget(void){return "";}
WEAK int AW_MwConsoleLine(const char *text){(void)text;return 0;}
WEAK void AW_RecorderDraw(void){}
/* dbg tp's settlements box (aw_tpplaces.c, TP-PICKER-57): no table in fixtures, so the scene picker opens as before. */
WEAK int AW_TpPlacesOpen(void){return 0;}
/* dbg tp TEXT through the list (aw_tpplaces.c, DBG-TP-EXPANSION-ARRIVALS-66): no list in fixtures, so the name is unknown. */
WEAK int AW_TpPlacesFind(const char *text){(void)text;return 0;}
/* a named place that is a being (aw_tpplaces.c, DBG-TP-LORDVIVEC-69): no list in fixtures, so no such row. */
WEAK int AW_TpBeingByIdGo(const char *id){(void)id;return 0;}
/* The scripts' control switches (aw_story.c, MWSCRIPT-PLAYER-CONTROL-62): every switch on in fixtures without it. */
WEAK int AW_ControlAllowed(int controls){(void)controls;return 1;}
WEAK int AW_ControlsDisabled(void){return 0;}
/* the opening's carried scripts switch them (aw_intro.c, aw_opening.c; OPENING-FIGHTING-ON-BEFORE-PAPERS-66): kept */
WEAK int AW_ControlSet(int controls,int enable){(void)controls;(void)enable;return 1;}
/* dbg weapon / dbg gear's box (aw_gearbox.c, WEAPONS-57): no box in fixtures. */
WEAK int AW_GearBoxOpen(int kind){(void)kind;return 0;}
/* dbg give's item picker and count box (aw_gearbox.c, DBG-GIVE-MONEY-62): no box in fixtures. */
WEAK int AW_GiveBoxOpen(void){return 0;}
WEAK int AW_GiveCountBoxOpen(void){return 0;}
/* dbg noburden's mode (aw_move.c, DBG-NOBURDEN-62): off in fixtures without the movement code. */
WEAK int AW_MoveNoBurdenOn(void){return 0;}
WEAK void AW_MoveNoBurdenSet(int on){(void)on;}
/* JUMP-LEVITATE-ICARIAN-PHYSICS-72: the player's air inertia (aw_move.c; aw_loadfail.c's New Game reset), none in
 * fixtures without the movement code; aw_walk.c's fall and flight hooks, which aw_move.c sets, for fixtures with
 * aw_move.c and no aw_walk.c (NULL: no hook) */
WEAK void AW_MoveAirInertia(float xy[2]){xy[0]=xy[1]=0;}
WEAK void AW_MoveAirReset(void){}
WEAK int (*aw_walk_fall)(struct edict_s *p,float *move_vz,float *end_vz);
WEAK int (*aw_walk_levitating)(struct edict_s *p);
/* superspeed's endless stamina (aw_combat.c, DBG-SUPERSPEED-62): nothing to fill in fixtures without the fight sheet. */
WEAK void AW_CombatPlayerFatigueFill(void){}
/* The places known on the map (aw_actorstate.c, ShowMap and the cells entered, MAP-ORIGINAL-POI-66) and the cells'
 * original names (aw_world.c): fixtures without them know no place and name no cell. */
WEAK int AW_RevealedCount(void){return 0;}
WEAK const char *AW_RevealedAt(int i){(void)i;return NULL;}
WEAK int AW_RevealedAdd(const char *text){(void)text;return 0;}
WEAK const char *AW_RegionNameAt(const float *position){(void)position;return NULL;}
/* MAP-VERSION-2-DEFAULT-68: the map's title (aw_world.c AW_CellNameAt, aw_hud.c AW_HudPlayerCell): no name, no cell */
WEAK const char *AW_CellNameAt(const float *position){(void)position;return NULL;}
WEAK int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region){
    (void)x;(void)y;if(size>0)id[0]=0;if(region)*region=NULL;return 0;}
/* the map's close key (aw_worldui.c map_own_key, the footer's words): the player's bindings (keys.c) and the bound key's
 * name (aw_textdef.c, not in its host-test build): none bound in fixtures without them */
WEAK char *keybindings[256];
#include "aw_textdef.h"
WEAK const char *AW_TextBoundKeyForCommand(const char *command){(void)command;return NULL;}
WEAK int AW_RegionIndexAt(const float *position){(void)position;return -1;}
/* The draw distance's arrival event (aw_fog.c, REGIONAL-DRAW-DISTANCE-68): nothing to recompute in fixtures without it. */
WEAK void AW_DrawDistanceArrive(const float *origin){(void)origin;}
/* The map's explored land (aw_mapfog.c, MAP-ORIGINAL-POI-66 stage 2): nothing explored in fixtures without it. */
WEAK void AW_MapFogReset(void){}
WEAK int AW_MapFogReveal(float x,float y){(void)x;(void)y;return 0;}
WEAK int AW_MapFogSeen(float x,float y){(void)x;(void)y;return 0;}
WEAK int AW_MapFogCells(void){return 0;}
WEAK int AW_MapFogRow(int i,int *x,int *y,const unsigned char **bits){(void)i;(void)x;(void)y;(void)bits;return 0;}
WEAK int AW_MapFogExport(unsigned char *out,int capacity){(void)out;(void)capacity;return 0;}
WEAK int AW_MapFogImport(const unsigned char *p,int bytes){(void)p;(void)bytes;return -1;}
WEAK void AW_MapFogLeftOut(int *cells,int *rooms){if(cells)*cells=0;if(rooms)*rooms=0;}
WEAK const unsigned char *AW_MapFogRoomBits(const char *room){(void)room;return NULL;}
/* Stage 3: the rooms' fog, the scene's doors and the interior test: no room explored, no door, outdoors. */
WEAK int AW_MapFogRoomReveal(const char *room,float x,float y,const float *mins,const float *maxs){(void)room;(void)x;(void)y;(void)mins;(void)maxs;return 0;}
WEAK int AW_MapFogRoomSeen(const char *room,float x,float y,const float *mins,const float *maxs){(void)room;(void)x;(void)y;(void)mins;(void)maxs;return 0;}
WEAK int AW_MapFogRooms(void){return 0;}
WEAK int AW_SceneMapDoor(int i,float *point,const char **name){(void)i;(void)point;(void)name;return -1;}
/* MAP-MULTI-MARKERS-66 (aw_mapmarks.c) in fixtures without it: no marker, no hot marker; no compass strip */
WEAK const void *AW_MapMark(int i){(void)i;return 0;}
WEAK int AW_MapHotGet(float *x,float *y){(void)x;(void)y;return 0;}
WEAK void (*aw_hud_compass_draw)(void);
/* the map's marker command and the compass (aw_worldui.c) in fixtures without the console or the renderer */
WEAK refdef_t r_refdef;
/* the save codec's marker hooks (aw_save_codec.c) in fixtures that link the map without the codec */
WEAK int (*aw_save_markers_encode)(unsigned char *out,int capacity);
WEAK int (*aw_save_markers_decode)(const unsigned char *p,int n,int commit);
WEAK void (*aw_save_markers_loaded)(void);
WEAK void (*aw_save_markers_reset)(void);
/* the place's unload hook aw_actors.c binds (aw_save.c AW_SaveLeave, SAVE-ACTOR-ROWS-256-66) in fixtures that link the
 * actors without the save writer */
WEAK void (*aw_save_actor_leave)(struct edict_s *e);
WEAK void AW_SaveCaptureActor(struct edict_s *e){(void)e;}   /* the released actor's saved row (aw_save.c) */
/* a save's load waiting for its map, and its list (aw_save.c; LOAD-JOINS-READ-OLD-LIST-REROLL-75): none here */
WEAK int AW_SaveLoadPending(void){return 0;}
WEAK struct aw_ledger_s *AW_SaveLoadLedger(void){return 0;}
/* the actors' AI packages a save keeps (aw_ambient.c; SAVE-PACKAGES-LOAD-READS-64-75): none here */
#include <stdint.h>
WEAK int AW_AmbientPackagesHere(uint32_t **list,int *window,int *waiting){*list=0;*window=*waiting=0;return 0;}
WEAK int AW_AmbientPackagesLast(int *left){if(left)*left=0;return 0;}
WEAK char *Cmd_Argv(int arg){(void)arg;return "";}
WEAK int AW_Interior(void){return 0;}
/* DOOR-ARRIVAL-INSIDE-ACTOR-66 (world.c) in fixtures without it: the body rule's switch (sv_main.c registers it), the
 * stuck search's position test (sv_phys.c SV_CheckStuck; a fixture's own SV_TestEntityPosition answers, as before)
 * and the arrival's overlap check (aw_scene.c: nobody overlaps). */
WEAK cvar_t aw_body_overlap={"aw_body_overlap","1",false,false,1,NULL};
extern edict_t *SV_TestEntityPosition(edict_t *e) WEAK;
WEAK edict_t *SV_TestWorldPosition(edict_t *e){return SV_TestEntityPosition?SV_TestEntityPosition(e):NULL;}
WEAK edict_t *AW_BodyOverlapping(edict_t *e){(void)e;return NULL;}
/* COURTYARD-ARRIVAL-STUCK-66: the special maps' boundary mark (world.c), which pr_edict.c's entity parse hands the
 * "aw_clip" key to: nothing marked in fixtures that link the parse without world.c */
void AW_BoundaryKey(edict_t *ent,const char *value);
WEAK void AW_BoundaryKey(edict_t *ent,const char *value){(void)ent;(void)value;}
/* ACTOR-HEALTH-STATES-74: an actor's health and death (aw_actorhealth.c) in fixtures that do not link it, as the
 * module answers in a game without an actor table: dead or hurt only by its fight (aw_combat.c AW_CombatSlotState, or
 * its stand-in above: 2 a fight's body, its sheet's health while it fights), alive with no values otherwise. A
 * fixture that links the module gets the real one (tests/test_actor_health_native.py tests it with the record). */
#include "aw_actorhealth.h"
WEAK int AW_ActorIsDead(edict_t *e){return e && !e->free && AW_CombatSlotState(e,NULL)==2;}
/* its Health Percent by its fight (aw_combat.c, when linked), else no values; a fight's sheet onto no record */
extern int AW_CombatHealthPercent(edict_t *e) WEAK;
WEAK int AW_ActorHealthPercent(edict_t *e){return e && !e->free && AW_CombatHealthPercent?AW_CombatHealthPercent(e):-1;}
WEAK int AW_ActorSheetSync(edict_t *e){(void)e;return 0;}
/* the fights' sheets onto their records (aw_combat.c, when linked) */
WEAK void AW_CombatSheetsStore(void){}
WEAK int AW_ActorIsAlive(edict_t *e){return e && !e->free && !AW_ActorIsDead(e);}
WEAK int AW_ActorVitals(edict_t *e,aw_vitals_t *out){
    float h=0;int state=e && !e->free?AW_CombatSlotState(e,&h):0;
    memset(out,0,sizeof(*out));
    if(state){out->source=AW_VITALS_SHEET;out->current[AW_VITAL_HEALTH]=h;out->dead=state==2;}
    return e && !e->free;
}
WEAK float AW_ActorHealth(edict_t *e){aw_vitals_t v;AW_ActorVitals(e,&v);return v.current[AW_VITAL_HEALTH];}
WEAK int AW_ActorHurt(edict_t *e){(void)e;return 0;}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): the record's bound items (aw_actorstate.c) and their rows (aw_mwhost.c) in
 * fixtures that link neither, as a game answers before any bound item was named: none (tests/test_actorstate.py
 * BoundWearTests tests the real ones) */
#include "aw_actorstate.h"
WEAK unsigned long AW_ActorBoundSlots(const aw_actor_t *a){(void)a;return 0;}
WEAK int AW_ActorIsBoundItem(int item){(void)item;return 0;}
WEAK int AW_ActorItemSlot(const aw_item_t *it){(void)it;return -1;}
WEAK int AW_ActorBoundEffects(const aw_actor_t *a){(void)a;return 0;}
/* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): the set a record wears against its fight sheet's (aw_actorstate.c), in
 * fixtures that do not link it: no record, the sheet as it was made (tests/test_actorstate.py WornSetTests tests it) */
WEAK int AW_ActorWornChange(const aw_actor_t *a,const unsigned char *skills,float unarmored,int one_hand,
                            float (*rate)(int item,const unsigned char *skills,int *klass),aw_actor_worn_change_t *out){
    (void)a;(void)skills;(void)unarmored;(void)one_hand;(void)rate;
    if(out){memset(out,0,sizeof(*out));out->shield=-2;}
    return 0;
}
WEAK int AW_ActorSheetApart(const aw_actor_t *a){(void)a;return 0;}
/* the fight sheet's pieces (aw_actorstate.c), in fixtures that do not link it: none known (the worn marks stand) */
WEAK int AW_ActorSheetSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]){
    int k;(void)a;for(k=0;k<AW_ACTOR_SLOTS;k++)slots[k]=-1;return 0;}
int AW_MwscriptBoundRow(int i);
WEAK int AW_MwscriptBoundRow(int i){(void)i;return -1;}
/* aw_mwvm.c: the running run's last journal topic (a travel's record, aw_mwhost.c AITravel): none in fixtures without
 * the interpreter */
WEAK int AW_MwvmRunTopic(void){return -1;}
/* aw_dialwin.c: the answer whose result script runs now (a travel's record): none in fixtures without the window */
int AW_DialResultOrigin(char *topic,int size,long *entry);
WEAK int AW_DialResultOrigin(char *topic,int size,long *entry){(void)topic;(void)size;(void)entry;return 0;}
/* aw_shotlog.c: dbg logtofile, off in fixtures that link host.c without it (the frame's flag clear, nothing to close) */
#include "aw_shotlog.h"
WEAK int aw_logtofile_open;
WEAK void AW_LogToFileFrame(void){}
WEAK void AW_LogToFileQuit(void){}
/* aw_route.c: dbg route, off in fixtures that link host.c without it (the frame's pointer test, NULL: nothing runs;
 * DBG-INTERACT-ROUTES-73) */
#include "aw_route.h"
WEAK void (*aw_route_frame)(void);
/* DBG-MENUSPEED-75: dbg menudelay's scripted input (aw_menudelay.c): a fixture without it gives every input at once,
 * as the delay off does, through the same entry points (a fixture without the mouse's entry point moves nothing) */
#pragma weak IN_AWMouseEvent
void IN_AWMouseEvent(int dx,int dy);
WEAK int AW_ScriptKey(int key,int shift,int tag){
    (void)tag;if(shift)Key_Event(K_SHIFT,true);Key_Event(key,true);Key_Event(key,false);if(shift)Key_Event(K_SHIFT,false);return 1;}
WEAK int AW_ScriptButton(int key,int down,int tag){(void)tag;Key_Event(key,down?true:false);return 1;}
WEAK int AW_ScriptMove(int dx,int dy,int tag){(void)tag;if(IN_AWMouseEvent)IN_AWMouseEvent(dx,dy);return 1;}
WEAK int AW_ScriptCheck(int tag){(void)tag;return 1;}
/* TOOLKIT-LIVE-TEST-VIEW-73: dbg watchpace's reading pause (the book reader's take and close): none, at once */
WEAK int AW_ScriptRead(int tag){(void)tag;return 1;}
WEAK void AW_ScriptOnDone(int tag,void (*fn)(int tag)){(void)tag;(void)fn;}
WEAK int AW_ScriptBusy(void){return 0;}
WEAK int AW_ScriptNow(void){return 1;}
WEAK int AW_MenuDelayMs(void){return 0;}
WEAK double AW_MenuDelayHeld(void){return 0;}
/* dbg completegamerestart (aw_intro.c): a fixture without aw_movie.c has no movie to close */
WEAK void AW_MovieCancel(void){}
/* dbg menurows, menu pick and exitmenu (aw_menu.c, DBG-NEWGAME-MAINMENU-ALIASES-77): a fixture without aw_movie.c has no
 * video playing, and one without console.c no reply count of its own */
WEAK int AW_MovieActive(void){return 0;}
WEAK int con_asked_reply;
/* aw_winkeys.c hands the menu's words to aw_menu.c: a fixture without aw_menu.c has no menu to work */
WEAK void AW_MenuScriptWords(const char *what,const char *label){(void)what;(void)label;}
/* ACTOR-WATER-WALKING-NOT-APPLIED-75: a path search's cell on water (aw_walk.c AW_WalkWaterCell): a fixture without
 * aw_walk.c has no Water Walking, so never a floor on the water */
WEAK int AW_WalkWaterCell(edict_t *e,float x,float y,float z,float span,float *floor_z)
{(void)e;(void)x;(void)y;(void)z;(void)span;(void)floor_z;return 0;}
/* ARCHER-WAITS-UNDER-PLAYER-79: a fighter's way over its room's path grid (aw_fightway.c): a fixture without that file
 * has no grid, so the straight walk alone */
WEAK int AW_FightWay(int slot,edict_t *e,edict_t *t,int ask,int sight,int goal[3])
{(void)slot;(void)e;(void)t;(void)ask;(void)sight;(void)goal;return 0;}
WEAK void AW_FightWayForget(int slot){(void)slot;}
WEAK void AW_FightWayCounts(unsigned long out[8]){int k;for(k=0;k<8;k++)out[k]=0;}
/* CREATURE-HOSTILE-FLEES-67: the CHIM world's ground hooks (aw_walk.c holds them, chim_world.c and chim_far.c set them)
 * and the landing on the held ground (aw_walk.c AW_ActorGroundSettle): a fixture without aw_walk.c has no CHIM frame,
 * so the hooks stay NULL (the collision holds every point) and nothing lands */
WEAK int (*aw_chim_ground)(const float *origin);
WEAK int (*aw_chim_ground_span)(const float *origin,float *zmin,float *zmax);
WEAK int (*aw_chim_floor)(const vec3_t origin,float *lowest,float *surface);
WEAK int AW_ActorGroundSettle(struct edict_s *e,float up,float down){(void)e;(void)up;(void)down;return 0;}
/* REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: the aggressive actors near the player at a rest (aw_ambient.c
 * AW_AmbientEnemiesNearby): a fixture without aw_ambient.c's engine part has no actors' slots, so none */
WEAK int AW_AmbientEnemiesNearby(edict_t *p,char *first,int size)
{(void)p;if(first && size>0)first[0]=0;return 0;}
/* the player's fighters for the rest's one check (aw_combat.c AW_CombatPlayerFighter): a fixture without aw_combat.c has
 * no fights, so none; and the check itself (aw_wait.c AW_RestEnemiesNear) for one with aw_levelup.c and without
 * aw_wait.c: no enemies */
WEAK const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference)
{(void)n;(void)distance;(void)pure_water;(void)reference;return NULL;}
WEAK int AW_RestEnemiesNear(edict_t *p,char *first,int size)
{(void)p;if(first && size>0)first[0]=0;return 0;}
/* JOURNAL-LOOK-NOT-ORIGINAL-75: the window inks (aw_ui.c) the journal draws its red and link blues in: a fixture
 * without aw_ui.c gets the three entries, no journal palette asked, and nothing recorded or shown */
WEAK byte *(*aw_journal_palette)(void);
/* READING-PAPER-BACKGROUNDS-75 (D3): the book and scroll reader's palette hook (aw_ui.c asks it, aw_reader.c sets it)
 * and the console letters its line of keys is drawn in (aw_console_glyphs.c): a fixture without them has none and draws
 * none */
WEAK byte *(*aw_reader_palette)(void);
WEAK int AW_ConsoleCharWidth(void){return 8;}
WEAK int AW_ConsoleCharHeight(void){return 8;}   /* DBG-SCREEN-REPORT-73: the line of keys recorded as drawn */
WEAK void AW_ConsoleCharacter(int x,int y,int c){(void)x;(void)y;(void)c;}
WEAK int AW_UIInk(int k){static const int entry[3]={240,236,253};return k>=0 && k<3?entry[k]:-1;}
WEAK void AW_UIInksShown(const unsigned long *rgb,int n){(void)rgb;(void)n;}
WEAK byte *AW_UIInkPaletteInto(byte *out,const unsigned long *rgb,int n){(void)out;(void)rgb;(void)n;return NULL;}
/* READING-PAPER-BACKGROUNDS-75: the reading paper (aw_ui.c): a fixture without aw_ui.c has none, so the journal draws
 * its plain pages and its buttons' text */
WEAK int AW_UIPaperOpen(void){return 0;}
WEAK void AW_UIPaperClose(void){}
WEAK int AW_UIPaperArt(const char *name,int x,int y){(void)name;(void)x;(void)y;return 0;}
WEAK int AW_UIPaperButton(const char *name,int state,int x,int y,int *w,int *h)
{(void)name;(void)state;(void)x;(void)y;(void)w;(void)h;return 0;}
WEAK byte *AW_UIPaperPaletteInto(byte *out,const unsigned long *rgb,int n){(void)out;(void)rgb;(void)n;return NULL;}
/* READING-FONT-SIZES-75: no reading letters at 13 to 15 without aw_ui.c (the journal draws them at 12); a line's
 * baseline row as the reading font's (READING-PAPER-BACKGROUNDS-75 v5) */
WEAK int AW_UIReadingMeasure(int size,const char *text,int *ink_left,int *ink_width)
{(void)size;(void)text;(void)ink_left;(void)ink_width;return 0;}
WEAK int AW_UIReadingText(int size,int x,int base,const char *text,int color)
{(void)size;(void)x;(void)base;(void)text;(void)color;return 0;}
WEAK int AW_UIBaseline(void){return 10;}
/* ARENA-DUEL-NO-ANIMATIONS-78: a cable duel's bars and weapon (aw_ui.c): none in fixtures without it */
WEAK int (*aw_duel_bars)(float current[3],float maximum[3]);
WEAK const char *aw_duel_weapon;
/* DBG-SCREEN-REPORT-73: the count box over the loot window (aw_worldui.c): the strip's part of the screen report
 * (aw_cstrip.c AW_CStripScreen) asks whether one is up; a fixture without aw_worldui.c has none */
#include "aw_statswin.h"
WEAK int AW_WorldUICountBoxOverCount(void){return 0;}
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the travel box (aw_scene.c) and the menus' pointer it has (aw_menu.c): a fixture
 * without aw_scene.c has no travel box up (the HUD and the menus as before); one without aw_menu.c has the pointer at the
 * menu's start, unseen; one without aw_worldui.c has the world windows' pointer at their start */
WEAK int AW_TravelBoxUp(void){return 0;}
WEAK void AW_TravelHoverReport(void){}
WEAK int AW_MenuPointer(int *x,int *y){*x=160;*y=63;return 0;}
WEAK void AW_MenuPointerPlace(int x,int y){(void)x;(void)y;}
WEAK void AW_WorldUIPointer(int *x,int *y){*x=160;*y=100;}
