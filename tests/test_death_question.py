# SPDX-License-Identifier: GPL-3.0-only
"""The question after a death and the saved game it loads (DEATH-BOX-SAVE-MAP-ID-79, docs/THIRD_PERSON.md): only a save
that was checked, named and drawn is loaded, each by a yes of its own, and only No leads to the main menu.

The engine's own death scene (aw_view.c from "the death scene" to its drawing: the search for a save, the choices, the
keys, the pointer and the box) runs as host C over a model of the save files, driven as the engine drives it: keys and
clicks through AW_ViewKey, all of an input poll's before the next drawing, and the question as AW_ViewDraw drew it."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']

STUBS = r"""
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <ctype.h>
typedef int qboolean;
#include "keys.h"
#include "aw_view.h"
#include "aw_msgbox.h"
#include "aw_savelist.h"
#include "aw_anim.h"
#define VectorCopy(a,b) ((b)[0]=(a)[0],(b)[1]=(a)[1],(b)[2]=(a)[2])
#define ROLL 2
typedef struct {const char *name,*string;int archive;float value;} cvar_t;
static cvar_t retry_cvar={"r","1",0,1};
static struct {int mode,primary;float orbit_yaw,orbit_pitch,distance;} view;
static struct {float viewangles[3];int viewentity;} cl;
static double host_frametime=.1;
static struct {char name[32];} aw_story={"Hors"};
static aw_anim_play_t body_play;
static struct {int width,height;} vid={320,200};
static float death_angles[3];static aw_death_t death;static int death_arena,acted,death_over,save_slot=-1;
static int death_mouse_x,death_mouse_y;static char save_label[64];
keydest_t key_dest=key_game;
static char load_text[160]="Most recent: '%s'. Load it?",yes_text[16]="Yes",no_text[16]="No";
int scr_copyeverything;
static int AW_PlayerDead(void){return 1;}
static int camera_on=1,arena;static float pause_seconds=1.5f;   /* set by test_death_camera.py */
static int death_camera(void){return camera_on;}
static float death_pause(void){return pause_seconds;}
static float death_seconds(void){return 25/15.f;}
static int AW_ArenaActive(void){return arena;}
static int fight,refights;                           /* a fight to restart; whether it restarts */
static int AW_CombatRetryAvailable(void){return fight!=0;}
static int AW_CombatRetry(void){if(fight<2)return 0;refights++;return 1;}
static int AW_CombatDeathMusicPlayed(void){return 1;}
static void AW_MusicDeath(void){}
static void IN_AWClearButtons(void){}
static void AW_UISubtitle(const char *a,const char *b,int c){(void)a;(void)b;(void)c;}
static int orbit_key(int k){(void)k;return 0;}
static int menus;
static void Cbuf_AddText(const char *t){(void)t;menus++;}
static void Con_Printf(const char *f,...){(void)f;}
static int AW_UIColor(int r,int g,int b){return r+g+b;}
static void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
static void AW_UIBox(int x,int y,int w,int h){(void)x;(void)y;(void)w;(void)h;}
static void AW_UITextBox(int x,int y,int w,int h,const char *t,int c){(void)x;(void)y;(void)w;(void)h;(void)t;(void)c;}
static int AW_UICursor(int x,int y){(void)x;(void)y;return 1;}
static const char *AW_UILine(const char *t,int w,char *out,int n){(void)w;snprintf(out,(size_t)n,"%s",t);return "";}
static char drawn[256];                              /* the question on the screen */
static void AW_UICenteredLines(int x,int y,int w,int h,const char *t){
    (void)x;(void)y;(void)w;(void)h;snprintf(drawn,sizeof(drawn),"%s",t);}
/* the save files: a slot's save by its number (0 none that loads), the slot the search finds (-2: the newest number),
 * whether the whole read of a check comes through (memory, the disk) */
static uint32_t file[21],loaded;
static int scan=-2,checks=1,loads,unchecked;
static uint32_t AW_SaveProfile(void){return 1;}
static int AW_SaveLatest(uint32_t p,char *l,int n){
    int i,best=-1;(void)p;(void)l;(void)n;
    if(scan!=-2)return scan;
    for(i=0;i<21;i++)if(file[i] && (best<0 || file[i]>file[best]))best=i;
    return best;}
static int AW_SaveSlotName(uint32_t p,int s,int (*f)(const char *),char *out,int size,aw_save_head_t *h){
    (void)p;(void)f;out[0]=0;h->generation=-1;if(!file[s] || !checks)return 0;
    h->generation=0;h->sequence=file[s];return snprintf(out,(size_t)size,"slot %d save %d",s,(int)file[s]);}
/* aw_save.c: 0 no generation of the slot loads, -1 another save than the one asked about, 1 its load queued */
static int AW_SaveReadChecked(uint32_t p,int s,const aw_save_head_t *h){
    (void)p;if(!file[s])return 0;if(h->generation<0 || h->sequence!=file[s])return -1;loads++;loaded=file[s];return 1;}
/* the loader that takes any save of the slot: not for this question */
static int AW_SaveRead(uint32_t p,int s){(void)p;if(!file[s])return 0;loads++;unchecked++;loaded=file[s];return 1;}
"""

MAIN = r"""
static void say(const char *what){
    printf("%s: %s | loads %d of %d, unchecked %d, menus %d, refights %d\n",what,drawn,loads,(int)loaded,unchecked,menus,refights);}
static void draw(void){strcpy(drawn,"-");AW_ViewDraw();}
static void die(const char *what,uint32_t save){
    memset(file,0,sizeof(file));file[3]=save;loads=unchecked=menus=refights=0;loaded=0;
    memset(&death,0,sizeof(death));begin_death();
    while(AW_DeathStep(&death,.1f,AW_DEATH_BODY_NONE)==AW_DEATH_FALLING)draw();
    draw();say(what);}
static void yes(const char *what){AW_ViewKey('y');say(what);}
static void click(int i){
    int r[4];AW_DeathBoxButtonRect(death.count,i,vid.width,vid.height,r);
    death_mouse_x=r[0]+r[2]/2;death_mouse_y=r[1]+r[3]/2;AW_ViewKey(K_MOUSE1);}
int main(void){
    puts("# a yes");die("asks",7);yes("yes");yes("once more");
    puts("# replaced since: two in one poll, then one after the drawing");
    die("asks",7);file[3]=8;yes("yes");yes("same poll");draw();say("drawn");yes("yes to it");
    puts("# the same with clicks");
    die("asks",7);file[3]=8;click(0);click(0);say("double click");draw();click(0);say("click");
    puts("# the check fails at the opening, then another save is there");
    checks=0;die("asks",7);yes("yes");draw();say("drawn");checks=1;file[3]=9;yes("yes");yes("same poll");draw();yes("yes to it");
    puts("# the check comes through between the opening and the yes");
    checks=0;die("asks",7);checks=1;yes("yes");yes("same poll");draw();yes("yes to it");
    puts("# replaced, and the search finds none");
    die("asks",7);file[3]=8;scan=-1;yes("yes");draw();yes("yes");draw();say("drawn");scan=-2;yes("found");draw();yes("yes to it");
    puts("# replaced, found, not checked");
    die("asks",7);file[3]=8;checks=0;yes("yes");draw();say("drawn");yes("yes");checks=1;draw();yes("checked");draw();yes("yes to it");
    puts("# gone, with nothing else, then with an older one");
    die("asks",7);file[3]=0;yes("yes");draw();yes("yes");draw();say("drawn");file[6]=5;yes("found");draw();yes("yes to it");
    puts("# No and the fight's restart are there while a new name waits to be drawn, and in the next death");
    die("asks",7);file[3]=8;yes("yes");AW_ViewKey('n');say("no");
    fight=1;die("asks",7);file[3]=8;yes("yes");click(2);say("no restart");yes("same poll");draw();yes("yes to it");
    fight=2;die("asks",7);file[3]=8;yes("yes");click(2);say("restart");fight=0;
    die("asks",7);yes("yes");
    puts("# no save");
    memset(file,0,sizeof(file));memset(&death,0,sizeof(death));loads=menus=0;begin_death();printf("choices %d\n",death.count);
    return 0;}
"""

SCENE = '/* ---- the death scene ---- */'
SCENE_END = '/* DBG-SCREEN-NO-DEATH-BOX-74 (aw_screen.h'


def run(view_text, tmp):
    """The lines of MAIN over the death scene of VIEW_TEXT (aw_view.c's text)."""
    scene = view_text[view_text.index(SCENE):view_text.index(SCENE_END)]
    (Path(tmp) / 'question.c').write_text(STUBS + scene + MAIN, encoding='utf-8')
    # only the box's button rectangles are wanted of aw_msgbox_rules.c: the linker drops the rest of it
    subprocess.run(['cc', '-Wall', '-Wno-unused-function', '-ffunction-sections', '-Wl,--gc-sections', *UBSAN,
                    '-I', str(SRC), '-o', tmp + '/question', tmp + '/question.c',
                    str(SRC / 'aw_view_rules.c'), str(SRC / 'aw_msgbox_rules.c'), str(SRC / 'aw_layout.c'), '-lm'], check=True)
    return subprocess.run([tmp + '/question'], check=True, capture_output=True, text=True).stdout.splitlines()


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class DeathQuestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            rows = run((SRC / 'aw_view.c').read_text(encoding='utf-8'), tmp)
        cls.parts = {}
        for row in rows:
            if row.startswith('# '):
                part = cls.parts.setdefault(row[2:], [])
            else:
                part.append(row)

    def lines(self, name, *want):
        """WANT: (step, the save the question names, loads, the save loaded, menus[, refights])."""
        got = []
        for row in self.parts[name]:
            step, question, loads, loaded, unchecked, menus, refights = re.fullmatch(
                r"(.*?): Most recent: '(.*?)'\. Load it\? \| loads (\d+) of (\d+), unchecked (\d+), menus (\d+), refights (\d+)",
                row).groups()
            self.assertEqual(unchecked, '0', row)
            got.append((step, question, int(loads), int(loaded), int(menus), int(refights)))
        self.assertEqual(got, [w if len(w) == 6 else w + (0,) for w in want])

    def test_a_yes_loads_the_save_the_question_named(self):
        self.lines('a yes', ('asks', 'slot 3 save 7', 0, 0, 0), ('yes', 'slot 3 save 7', 1, 7, 0),
                   ('once more', 'slot 3 save 7', 1, 7, 0))

    def test_a_replaced_save_is_named_on_the_screen_before_a_yes_counts(self):
        # the engine reads all of a poll's keys before it draws again: a second Y or the second click of a double click
        # came with the first name still on the screen
        self.lines('replaced since: two in one poll, then one after the drawing',
                   ('asks', 'slot 3 save 7', 0, 0, 0), ('yes', 'slot 3 save 7', 0, 0, 0), ('same poll', 'slot 3 save 7', 0, 0, 0),
                   ('drawn', 'slot 3 save 8', 0, 0, 0), ('yes to it', 'slot 3 save 8', 1, 8, 0))
        self.lines('the same with clicks', ('asks', 'slot 3 save 7', 0, 0, 0), ('double click', 'slot 3 save 7', 0, 0, 0),
                   ('click', 'slot 3 save 8', 1, 8, 0))

    def test_a_save_not_checked_yet_is_never_loaded(self):
        # the character's name in the question: a save is there, its check did not come through
        self.lines('the check fails at the opening, then another save is there',
                   ('asks', 'Hors', 0, 0, 0), ('yes', 'Hors', 0, 0, 0), ('drawn', 'Hors', 0, 0, 0), ('yes', 'Hors', 0, 0, 0),
                   ('same poll', 'Hors', 0, 0, 0), ('yes to it', 'slot 3 save 9', 1, 9, 0))
        self.lines('the check comes through between the opening and the yes',
                   ('asks', 'Hors', 0, 0, 0), ('yes', 'Hors', 0, 0, 0), ('same poll', 'Hors', 0, 0, 0),
                   ('yes to it', 'slot 3 save 7', 1, 7, 0))

    def test_a_search_that_finds_none_leaves_the_question(self):
        # before, the question lost its slot and the next yes went on to the main menu
        self.lines('replaced, and the search finds none',
                   ('asks', 'slot 3 save 7', 0, 0, 0), ('yes', 'slot 3 save 7', 0, 0, 0), ('yes', 'slot 3 save 7', 0, 0, 0),
                   ('drawn', 'slot 3 save 7', 0, 0, 0), ('found', 'slot 3 save 7', 0, 0, 0), ('yes to it', 'slot 3 save 8', 1, 8, 0))
        self.lines('replaced, found, not checked',
                   ('asks', 'slot 3 save 7', 0, 0, 0), ('yes', 'slot 3 save 7', 0, 0, 0), ('drawn', 'slot 3 save 7', 0, 0, 0),
                   ('yes', 'slot 3 save 7', 0, 0, 0), ('checked', 'slot 3 save 7', 0, 0, 0), ('yes to it', 'slot 3 save 8', 1, 8, 0))

    def test_a_save_that_is_gone(self):
        self.lines('gone, with nothing else, then with an older one',
                   ('asks', 'slot 3 save 7', 0, 0, 0), ('yes', 'slot 3 save 7', 0, 0, 0), ('yes', 'slot 3 save 7', 0, 0, 0),
                   ('drawn', 'slot 3 save 7', 0, 0, 0), ('found', 'slot 3 save 7', 0, 0, 0), ('yes to it', 'slot 6 save 5', 1, 5, 0))

    def test_the_other_choices_stay_while_a_new_name_waits(self):
        asks, yes = ('asks', 'slot 3 save 7', 0, 0, 0), ('yes', 'slot 3 save 7', 0, 0, 0)
        self.lines("No and the fight's restart are there while a new name waits to be drawn, and in the next death",
                   asks, yes, ('no', 'slot 3 save 7', 0, 0, 1),
                   asks, yes, ('no restart', 'slot 3 save 7', 0, 0, 0), ('same poll', 'slot 3 save 7', 0, 0, 0),
                   ('yes to it', 'slot 3 save 8', 1, 8, 0),
                   asks, yes, ('restart', 'slot 3 save 7', 0, 0, 0, 1),
                   asks, ('yes', 'slot 3 save 7', 1, 7, 0))

    def test_no_save_is_no_question_about_one(self):
        self.assertEqual(self.parts['no save'], ['choices 0'])

    def test_the_view_calls_no_loader_that_takes_any_save(self):
        view = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_view.c').read_text(encoding='utf-8'), flags=re.S)
        self.assertNotIn('AW_SaveRead(', view)


if __name__ == '__main__':
    unittest.main()
