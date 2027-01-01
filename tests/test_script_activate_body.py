# SPDX-License-Identifier: GPL-3.0-only
"""A script's Activate on an actor (SCRIPTED-PLACED-BODY-NOT-SEARCHED-79): every dead actor's body is searched, whatever its
entity is called, a living person is talked to, a living creature does nothing.

The dead tax collector near Seyda Neen is placed dead by the game data (entity class aw_corpse) and carries a script that
takes the use, writes the journal and passes it on with Activate: only an aw_npc's body opened, so his purse could not be
taken. The engine's own object_activate (aw_mwhost.c) runs as host C over stand-ins for the things it asks."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / 'engine' / 'aga' / 'src'
HEAD = r"""
#include <stdio.h>
#include <string.h>
#include <stdint.h>
typedef struct {int free;struct {int classname;} v;int dead;} edict_t;
static char names[64]="\0aw_npc\0aw_corpse\0aw_creature\0func_door",*pr_strings=names;
static edict_t actor;
static unsigned long activated;static int searched,talked,by_script;static const char *how="";
static void (*aw_event_dialogue)(void);
static int AW_HingedDoorActivate(uint32_t r){(void)r;return 0;}
static int AW_SceneActivate(uint32_t r){(void)r;return 0;}
static int AW_PlacedActivate(uint32_t r){(void)r;return 0;}
static int AW_ContainerActivate(uint32_t r){(void)r;return 0;}
static int entity_of_reference(uint32_t r){return r==288981?1:-1;}
static edict_t *edict_of(int n){return n==1?&actor:NULL;}
static int AW_CorpseActivate(edict_t *e,unsigned r){(void)r;if(!e || e->free || !e->dead)return 0;searched++;return 1;}
static void AW_DialWindowOpenedBy(const char *s){how=s?s:"";if(s)by_script++;}
static void AW_DialWindowTalkTo(edict_t *e){(void)e;talked++;}
static void dialogue(void){}
"""
MAIN = r"""
int main(void){
    static const int at[4]={1,8,18,30};int k,dead;
    aw_event_dialogue=dialogue;
    for(k=0;k<4;k++)for(dead=0;dead<2;dead++){
        actor.v.classname=at[k];actor.dead=dead;actor.free=0;searched=talked=by_script=0;
        object_activate(288981);
        printf("%s %s: searched %d talked %d\n",names+at[k],dead?"dead":"alive",searched,talked);
        if(by_script!=talked || how[0])return 1;
    }
    actor.v.classname=at[1];actor.dead=1;actor.free=1;searched=talked=0;object_activate(288981);
    printf("gone: searched %d talked %d\n",searched,talked);
    actor.free=0;object_activate(5);printf("no actor: searched %d talked %d, asked %lu\n",searched,talked,activated);
    return 0;}
"""


def function(text, start):
    at = text.index(start)
    depth = 0
    for i in range(text.index('{', at), len(text)):
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        if depth == 0:
            return text[at:i + 1]
    raise ValueError(start)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class ScriptActivateTests(unittest.TestCase):
    def test_a_dead_actor_is_searched_whatever_its_entity_is_called(self):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'use.c').write_text(HEAD + function(host, 'static void object_activate(uint32_t reference){') + MAIN,
                                             encoding='utf-8')
            subprocess.run(['cc', '-Wall', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-o', tmp + '/use', tmp + '/use.c'],
                           check=True)
            lines = subprocess.run([tmp + '/use'], check=True, capture_output=True, text=True).stdout.splitlines()
        self.assertEqual(lines, [
            'aw_npc alive: searched 0 talked 1', 'aw_npc dead: searched 1 talked 0',
            'aw_corpse alive: searched 0 talked 0', 'aw_corpse dead: searched 1 talked 0',
            'aw_creature alive: searched 0 talked 0', 'aw_creature dead: searched 1 talked 0',
            'func_door alive: searched 0 talked 0', 'func_door dead: searched 1 talked 0',
            'gone: searched 0 talked 0', 'no actor: searched 0 talked 0, asked 10'])


if __name__ == '__main__':
    unittest.main()
