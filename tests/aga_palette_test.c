/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include <assert.h>
client_state_t cl;
entity_t cl_entities[MAX_EDICTS];
viddef_t vid;
double host_frametime;
static byte base[768], output[768];
byte *host_basepal=base;
static int reads;
static byte menu[768];static int menu_active,scene_menu;
static int frozen,shifts;
int AW_LoadingFrozen(void){return frozen;}
/* LOADING-BAR-GOLD-NOT-PINK-73: aw_ui.c writes the loading bar's colours into the held frame's free entries; here one
 * colour (200,150,80 through the gamma table) into entry HELD, none at 0 */
static int held,held_asks;
int AW_UIHeldInks(byte *pal,const byte *gamma){
 held_asks++;if(!held)return 0;
 pal[held*3]=gamma[200];pal[held*3+1]=gamma[150];pal[held*3+2]=gamma[80];return 1;
}
byte *AW_MoviePalette(void){return NULL;}
byte *AW_UIMenuPalette(void){return scene_menu?base:menu_active?menu:NULL;}
int MSG_ReadByte(void){return reads++ ? 40 : 0;}
float MSG_ReadCoord(void){return 0;}
void VID_ShiftPalette(unsigned char *pal){memcpy(output,pal,768);shifts++;}
/* aw_lava.c's contents shift, as it answers with its defaults when the eye is in lava (aw_lava_tint 128 4 4,
 * aw_lava_tint_max 230); out of lava it leaves the shift to view.c. */
int AW_LavaContentsShift(int contents,int rgb[3],int *percent){
 if(contents!=CONTENTS_LAVA)return 0;
 rgb[0]=128;rgb[1]=4;rgb[2]=4;*percent=230;return 1;
}
void V_SetContentsColor(int);
void V_ParseDamage(void);
void V_UpdatePalette(void);
extern cvar_t v_gamma;
extern int v_palette_serial;
/* THUNDER-FLASH-NOT-DRAWN-70: the weather's flash and a magic shell's tint, as aw_weathersnd.c and aw_magic.c give them */
extern int (*aw_view_flash)(int rgb[3],int *percent);
extern int (*aw_view_tint)(int rgb[3],int *percent);
static int flash_now;
static int test_flash(int rgb[3],int *percent){if(flash_now<=0)return 0;rgb[0]=rgb[1]=rgb[2]=255;*percent=flash_now;return 1;}
static int test_shell(int rgb[3],int *percent){rgb[0]=40;rgb[1]=60;rgb[2]=255;*percent=64;return 1;}
int main(void) {
 int red,blue,previous_shifts;
 memset(base,128,sizeof(base));v_gamma.value=1;host_frametime=0;
 V_SetContentsColor(CONTENTS_EMPTY);V_UpdatePalette();
 assert(output[0]==128 && output[1]==128 && output[2]==128);
 V_SetContentsColor(CONTENTS_WATER);V_UpdatePalette();
 assert(cl.cshifts[CSHIFT_DAMAGE].percent==0);
 assert(output[2]>output[1] && output[1]>output[0]);
 red=output[0];blue=output[2];
 V_ParseDamage();V_UpdatePalette();
 assert(cl.cshifts[CSHIFT_DAMAGE].percent>0);
 assert(output[0]>red && output[2]<blue); /* Red damage over blue water. */
 assert(cl.cshifts[CSHIFT_CONTENTS].percent>0);
 host_frametime=2;V_UpdatePalette();V_UpdatePalette();
 assert(cl.cshifts[CSHIFT_DAMAGE].percent==0);
 assert(output[0]==red && output[2]==blue); /* Water persists as damage fades. */
 host_frametime=0;V_SetContentsColor(CONTENTS_EMPTY);V_UpdatePalette();
 assert(output[0]==128 && output[1]==128 && output[2]==128);
 reads=0;V_ParseDamage();V_UpdatePalette();
 assert(output[0]>output[1] && output[1]==output[2]); /* Damage on land. */
 V_SetContentsColor(CONTENTS_WATER);V_SetContentsColor(CONTENTS_EMPTY);
 assert(cl.cshifts[CSHIFT_DAMAGE].percent>0); /* Leaving water retains damage. */
 memset(menu,64,sizeof(menu));menu_active=1;V_UpdatePalette();assert(output[0]==64 && output[1]==64 && output[2]==64);
 menu_active=0;V_UpdatePalette();assert(output[0]>output[1]); /* World shift is restored without a gamma change. */
 frozen=1;previous_shifts=shifts;V_UpdatePalette();V_UpdatePalette();assert(shifts==previous_shifts);
 memset(cl.cshifts,0,sizeof(cl.cshifts));memset(cl.prev_cshifts,0,sizeof(cl.prev_cshifts));
 V_UpdatePalette();assert(shifts==previous_shifts); /* Disconnect cannot recolour the frozen world. */
 frozen=0;V_UpdatePalette();assert(shifts==previous_shifts+1 && output[0]==128 && output[1]==128);
 /* Lava: the blood-red contents shift replaces id's orange preset; green and blue fall far below red. */
 V_SetContentsColor(CONTENTS_LAVA);V_UpdatePalette();
 assert(cl.cshifts[CSHIFT_CONTENTS].destcolor[0]==128 && cl.cshifts[CSHIFT_CONTENTS].destcolor[1]==4);
 assert(output[0]>output[1]+40 && output[1]==output[2]);
 /* The death prompt and the world share the same base palette pointer.
  * Changing only UI ownership must remove and restore the contents tint. */
 scene_menu=1;V_UpdatePalette();
 assert(output[0]==128 && output[1]==128 && output[2]==128);
 scene_menu=0;V_UpdatePalette();
 assert(output[0]>output[1]+40 && output[1]==output[2]);
 V_SetContentsColor(CONTENTS_EMPTY);V_UpdatePalette();
 assert(output[0]==128 && output[1]==128 && output[2]==128);
 /* DAMAGE-RED-HUE-67: a drop of the player's health starts the original's hit hue (129 0 0 at 40 of 256), which fades
  * out over half a second; a rise does not, nor a drop across a map change */
 host_frametime=0;cl.stats[STAT_HEALTH]=100;V_UpdatePalette();assert(cl.cshifts[CSHIFT_DAMAGE].percent==0);
 cl.stats[STAT_HEALTH]=110;V_UpdatePalette();assert(cl.cshifts[CSHIFT_DAMAGE].percent==0);
 cl.stats[STAT_HEALTH]=97;V_UpdatePalette();
 assert(cl.cshifts[CSHIFT_DAMAGE].percent==40 && cl.cshifts[CSHIFT_DAMAGE].destcolor[0]==129 &&
        cl.cshifts[CSHIFT_DAMAGE].destcolor[1]==0 && cl.cshifts[CSHIFT_DAMAGE].destcolor[2]==0);
 assert(output[0]>output[1] && output[1]==output[2]);           /* the world leans red */
 host_frametime=.25;V_UpdatePalette();assert(cl.cshifts[CSHIFT_DAMAGE].percent==20);
 V_UpdatePalette();assert(cl.cshifts[CSHIFT_DAMAGE].percent==0);  /* gone after half a second */
 host_frametime=0;V_UpdatePalette();assert(output[0]==128 && output[1]==128 && output[2]==128);
 {static model_t other;cl.worldmodel=&other;cl.stats[STAT_HEALTH]=50;V_UpdatePalette();
  assert(cl.cshifts[CSHIFT_DAMAGE].percent==0);cl.worldmodel=NULL;}
 /* THUNDER-FLASH-NOT-DRAWN-70: a lightning strike's flash (aw_weathersnd.c through aw_view_flash: white at the
  * flash's share) lightens every colour of the world's palette; a script's fade stays the last shift, so a black screen
  * stays black under a strike; the menu's palette takes no flash; a magic shell's tint keeps the slot */
 host_frametime=0;V_SetContentsColor(CONTENTS_EMPTY);V_UpdatePalette();
 assert(output[0]==128 && output[1]==128 && output[2]==128);
 assert(CSHIFT_POWERUP<CSHIFT_FADE && CSHIFT_FADE==NUM_CSHIFTS-1);
 aw_view_flash=test_flash;flash_now=144;V_UpdatePalette();
 assert(output[0]==128+(144*127>>8) && output[0]==output[1] && output[1]==output[2]);   /* 199: 56 % toward white */
 V_ScreenFade(1,0);V_UpdatePalette();
 assert(output[0]==0 && output[1]==0 && output[2]==0);                                   /* faded out: still black */
 V_ScreenFade(0,0);V_UpdatePalette();assert(output[0]==199);
 memset(menu,64,sizeof(menu));menu_active=1;V_UpdatePalette();assert(output[0]==64);menu_active=0;
 aw_view_tint=test_shell;V_UpdatePalette();assert(output[2]>output[0]);aw_view_tint=NULL;   /* the shell's blue tint */
 flash_now=36;V_UpdatePalette();assert(output[0]==128+(36*127>>8));                       /* a far strike: 145 */
 flash_now=0;V_UpdatePalette();assert(output[0]==128);                                   /* the flash gone */
 aw_view_flash=NULL;V_UpdatePalette();
 /* PALETTE-PER-AREA-72: a palette set reads another palette into host_basepal (the pointer stays) and counts
  * v_palette_serial up (aw_palset.c): the shown palette follows on the next update, once. Colours written without the
  * count show no shift; a set read while the loading screen holds its frame shows when the frame is released. */
 previous_shifts=shifts;memset(base,100,sizeof(base));V_UpdatePalette();assert(shifts==previous_shifts && output[0]==128);
 v_palette_serial++;V_UpdatePalette();V_UpdatePalette();
 assert(shifts==previous_shifts+1 && output[0]==100 && output[1]==100 && output[2]==100);
 frozen=1;memset(base,128,sizeof(base));v_palette_serial++;V_UpdatePalette();assert(shifts==previous_shifts+1 && output[0]==100);
 frozen=0;V_UpdatePalette();V_UpdatePalette();assert(shifts==previous_shifts+2 && output[0]==128 && output[2]==128);
 /* LOADING-BAR-GOLD-NOT-PINK-73: a held frame keeps the palette it was shown in (here the water's tint) on every entry
  * but the loading bar's free one, written once as the hold begins; the world's palette comes back on release */
 {
  static byte shown[768];int i;
  host_frametime=0;V_SetContentsColor(CONTENTS_WATER);V_UpdatePalette();
  memcpy(shown,output,sizeof(shown));assert(shown[2]>shown[0]);previous_shifts=shifts;
  held=7;held_asks=0;frozen=1;V_UpdatePalette();V_UpdatePalette();V_UpdatePalette();
  assert(held_asks==1 && shifts==previous_shifts+1);
  assert(output[21]==200 && output[22]==150 && output[23]==80);
  for(i=0;i<768;i++)if(i<21 || i>23)assert(output[i]==shown[i]);
  frozen=0;V_UpdatePalette();assert(shifts==previous_shifts+2 && !memcmp(output,shown,sizeof(shown)));
  held=0;frozen=1;V_UpdatePalette();assert(shifts==previous_shifts+2);   /* nothing to write: no new palette */
  frozen=0;V_SetContentsColor(CONTENTS_EMPTY);V_UpdatePalette();
 }
 puts("blue water, red damage, blood-red lava, combined shifts, fading and surfacing, the lightning flash, a palette set's "
      "palette passed");
 return 0;
}
