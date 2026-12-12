/* SPDX-License-Identifier: GPL-2.0-or-later */
#define main previous_menu_fixture_main
#include "aga_menu_test.c"
#undef main
/* Options > Audio: the page's four sliders in its framed group, 25 lines each (36, 61, 86, 111), then the two switch
 * rows of 16 (136, 152), the last ending at 168: inside the group's 4-line frame (its inside 34 .. 170). */
static void enter_audio(void){page(1);down(1);}
int main(void){
 int i,sets;
 vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=pixels;sv.active=true;M_Init();
 /* OPTIONS-SAVED-ON-CLOSE-73: the configuration is written when the window closes with a changed setting (an archived
  * cvar or a key binding), once per such close and never per change; a close with nothing changed writes nothing, and
  * photo mode writes nothing (its own settings stand in until it ends) */
 volume.next=&bgmvolume;bgmvolume.next=&effectsvolume;effectsvolume.next=&dialoguevolume;cvar_vars=&volume;
 key_dest=key_game;open_options();M_Keydown(K_ESCAPE);assert(config_writes==0);M_Keydown(K_ESCAPE);
 open_options();enter_audio();M_Keydown(K_RIGHTARROW);M_Keydown(K_RIGHTARROW);assert(config_writes==0);
 M_Keydown(K_ESCAPE);assert(config_writes==1 && key_dest==key_menu);M_Keydown(K_ESCAPE);
 open_options();enter_audio();M_Keydown(K_RIGHTARROW);M_Keydown(K_LEFTARROW);M_Keydown(K_ESCAPE);
 assert(config_writes==1);M_Keydown(K_ESCAPE);   /* changed and changed back: the same settings, no write */
 open_options();Key_SetBinding('k',"+jump");M_Keydown(K_ESCAPE);assert(config_writes==2);M_Keydown(K_ESCAPE);
 Key_SetBinding('k',NULL);
 photo_on=1;open_options();enter_audio();M_Keydown(K_LEFTARROW);M_Keydown(K_ESCAPE);assert(config_writes==2);
 M_Keydown(K_ESCAPE);photo_on=0;assert(key_dest==key_game);
 key_dest=key_game;open_options();enter_audio();assert(highlight_y==36 && highlight_w==280);
 M_Keydown(K_HOME);assert(volume.value==0 && bgmvolume.value==1 && effectsvolume.value==.75f && dialoguevolume.value==1);
 M_Keydown(K_END);assert(volume.value==1);M_Keydown(K_LEFTARROW);assert(fabs(volume.value-.95f)<.0001);
 keydown[K_SHIFT]=true;M_Keydown(K_LEFTARROW);keydown[K_SHIFT]=false;assert(fabs(volume.value-.94f)<.0001);
 M_Keydown(K_DOWNARROW);M_Keydown(K_HOME);assert(bgmvolume.value==0 && volume.value>.9f);
 M_Keydown(K_DOWNARROW);M_Keydown(K_HOME);assert(effectsvolume.value==0 && dialoguevolume.value==1);
 M_Keydown(K_DOWNARROW);M_Keydown(K_HOME);assert(dialoguevolume.value==0);
 /* Your footsteps (PLAYER-FOOTSTEPS-NONE-58): off by default, Enter or Left/Right toggles, Home does nothing */
 sets=audio_sets;M_Keydown(K_DOWNARROW);M_Draw();assert(highlight_y==136 && player_steps==0);
 M_Keydown(K_HOME);assert(player_steps==0 && audio_sets==sets);
 M_Keydown(K_ENTER);assert(player_steps==1);M_Keydown(K_RIGHTARROW);assert(player_steps==0);
 /* Menu click sound (UI-CLICK-SOUND-TOGGLE-73): on by default, below your footsteps; Enter or Left/Right turns it, Home
  * does nothing; the row says its state; no volume and not the footsteps move */
 M_Keydown(K_DOWNARROW);drawn[0]=0;M_Draw();assert(highlight_y==152 && highlight_w==280 && click_sound==1);
 assert(highlight_y+16<=170); /* the last row ends inside the group's frame (aw_menu.c GROUP_Y+GROUP_H-4) */
 assert(strstr(drawn,"Menu click sound: On|") && strstr(drawn,"Your footsteps: Off|"));
 assert(!strcmp(help,"Left/Right: change   Esc: back"));
 M_Keydown(K_HOME);assert(click_sound==1 && audio_sets==sets && player_steps==0);
 M_Keydown(K_ENTER);assert(click_sound==0);drawn[0]=0;M_Draw();assert(strstr(drawn,"Menu click sound: Off|"));
 M_Keydown(K_LEFTARROW);assert(click_sound==1);M_Keydown(K_RIGHTARROW);assert(click_sound==0);
 M_Keydown(K_ENTER);assert(click_sound==1 && audio_sets==sets && player_steps==0);
 down(1);assert(highlight_y==179 && highlight_w==74); /* Back */
 M_Keydown(K_ENTER);M_Draw();assert(!aw_menu_fullscreen());
 M_Keydown(K_ENTER);M_Draw();assert(aw_menu_fullscreen() && highlight_y==9 && highlight_w==66); /* Options and its Audio page stay selected */
 mx=160;my=100; /* opening Options centres the pointer */
 /* Absolute click, captured drag outside rail, release, and unrelated row hover. */
 click(193,81);assert(fabs(bgmvolume.value-.5f)<.0001);keydown[K_MOUSE1]=true;
 AW_MenuMouse(1000,0);mx=319;assert(bgmvolume.value==1);
 AW_MenuMouse(-1000,0);mx=0;assert(bgmvolume.value==0);
 keydown[K_MOUSE1]=false;sets=audio_sets;AW_MenuMouse(200,17);mx=200;my=98;assert(audio_sets==sets);
 click(134,98);assert(effectsvolume.value==0);keydown[K_MOUSE1]=true;AW_MenuMouse(118,0);mx=252;assert(effectsvolume.value==1);
 keydown[K_MOUSE1]=false;AW_MenuMouse(0,1);my++;sets=audio_sets;M_Draw();M_Draw();assert(audio_sets==sets);
 /* a click on either switch row turns that switch alone (the rows 136-152 and 152-168) */
 click(160,164);assert(click_sound==0 && player_steps==0 && audio_sets==sets);
 click(160,164);assert(click_sound==1);
 click(160,148);assert(player_steps==1 && click_sound==1);click(160,148);assert(player_steps==0 && audio_sets==sets);
 M_Keydown(K_ESCAPE);M_Keydown(K_ENTER);M_Draw();assert(aw_menu_fullscreen()); /* Esc also keeps the page */
 M_Keydown(K_ESCAPE);M_Keydown(K_ESCAPE);assert(key_dest==key_game && !changes && !quit);
 /* Front-end uses the same panel and returns to Options without restarting music. */
 front();M_Keydown(K_DOWNARROW);M_Keydown(K_DOWNARROW);M_Keydown(K_ENTER);down(1);
 sets=audio_sets;
 for(i=0;i<24;i++){M_Keydown(K_MWHEELDOWN);M_Draw();}
 assert(highlight_y==179 && highlight_w==74); /* Back stays selected. */
 M_Keydown(K_UPARROW);M_Draw();assert(highlight_y==152 && highlight_w==280);   /* Menu click sound */
 M_Keydown(K_UPARROW);M_Draw();assert(highlight_y==136 && highlight_w==280);   /* Your footsteps */
 M_Keydown(K_UPARROW);M_Draw();assert(highlight_y==111 && highlight_w==280);
 for(i=0;i<24;i++)M_Keydown(K_UPARROW);
 M_Draw();assert(highlight_y==9 && highlight_w==66); /* the tab row stays selected */
 M_Keydown(K_DOWNARROW);M_Draw();assert(highlight_y==36 && highlight_w==280);
 M_Keydown(K_DOWNARROW);M_Draw();assert(highlight_y==61 && highlight_w==280);
 assert(audio_sets==sets); /* Navigation cannot change the mix. */
 M_Keydown(K_ESCAPE);M_Draw();assert(!aw_menu_fullscreen());
 assert(key_dest==key_menu && !changes && !quit);return 0;
}
