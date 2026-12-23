# SPDX-License-Identifier: GPL-3.0-only
"""Companion Share (DIALOGUE-COMPANION-SHARE-MISSING-68, v0.0.70; docs/DIALOGUE_DESIGN.md "Companion Share"): the
wiring of the talk window's entry, the share window on the container strip and the script host's companion side. The
rules themselves run natively: the entry (tests/aga_dial_links_test.c AW_DialCompanionOffer), the profit and the closing
question (tests/aga_container_strip_test.c), the strip as a share (tests/aga_container_strip_open_test.c), the
companion's things on its record (tests/test_actorstate.py), the game's words (tests/test_levelup.py). The rules are the
original's as OpenMW 0.53 keeps them (mwgui/dialogue.cpp 441-442, 495-503, 619-620, 883-895; companionwindow.cpp;
companionitemmodel.cpp), written as our own code. Before v0.0.70 the talk window had no such entry and no share window
existed (the entry's slot mapped to no list code)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(text, start):
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


class TalkWindowEntry(unittest.TestCase):
    def test_the_entry_is_offered_by_the_companion_local_and_listed_last(self):
        win = code('aw_dialwin.c')
        refresh = body(win, 'static void refresh(void){')
        # the entry's slot maps to its list code (it was 0: never listed)
        self.assertIn('CODE_SERVICE(SERVICE_TRAINING),CODE_SERVICE(SERVICE_REPAIR),CODE_COMPANION};', refresh)
        self.assertNotIn('CODE_SERVICE(SERVICE_REPAIR),0};', refresh)
        self.assertIn('offers|=AW_DialCompanionOffer(AW_MwscriptCompanionLocal(speaker,&companion),companion);', refresh)
        self.assertLess(refresh.index('AW_DialCompanionOffer('), refresh.index('n=AW_DialSpecialEntries(offers,person,special);'))
        self.assertIn('#define CODE_COMPANION (-3600)', win)
        self.assertIn('if(list[r]==CODE_COMPANION)return companion_word[0]?companion_word:"Companion Share";',
                      body(win, 'static const char *label(void *ctx,int r){'))

    def test_choosing_it_ends_the_talk_and_opens_the_share_without_a_refusal(self):
        win = code('aw_dialwin.c')
        ask = body(win, 'static void ask(int r){')
        # the row recorded as chosen for dbg autodialogue's service step (DBG-TRAVEL-SERVICE-75), never refused
        self.assertIn('if(list[r]==CODE_COMPANION){served(label(NULL,r),0);share_after=1;return;}', ask)
        # no Service Refusal asked for it: it is handled before the services' branch
        self.assertLess(ask.index('CODE_COMPANION'), ask.index('if(service_refused()){served(name,1);return;}'))
        key = body(win, 'static int key(int k,int mouse_x,int mouse_y){')
        self.assertIn('return !fight_started && !travel_after && !leave_after && !share_after;', key)
        closed = body(win, 'static void closed(void){')
        self.assertIn('AW_CStripShareLater((unsigned)share_ref,pr_strings+e->v.netname);', closed)
        self.assertLess(closed.index('release();'), closed.index('AW_CStripShareLater('))
        opened = body(win, 'int AW_DialWindowOpen(edict_t *e,const char *greeting,int again){')
        self.assertIn('share_after=0;', opened)
        # a companion with no conversation opens its share at once (the Good Beast; dialogue.cpp 495-503)
        self.assertIn('if(AW_MwscriptCompanionShare(e)){', opened)
        self.assertLess(opened.index('AW_MwscriptCompanionShare(e)'), opened.index('"Dialogue: no dialogue row for %s'))


class ScriptHostSide(unittest.TestCase):
    def test_the_variables_by_name_and_the_hooks(self):
        host = code('aw_mwhost.c')
        self.assertIn('static const char *const names[2]={"companion","minimumprofit"};', host)
        slots = body(host, 'static void share_slots(int script,int *slot,int *type){')
        self.assertIn('keys=locn_keys(script,&n);', slots)
        self.assertIn('(keys[i]&0x3FFFFFFFu)==want[k]', slots)
        self.assertIn('type[k]=(int)(keys[i]>>30);', slots)
        # minimumProfit is a float in Mercenary_Calvus: written as a float, read cut to a whole number
        setter = body(host, 'static int share_local_set(uint32_t ref,int which,int value){')
        self.assertIn('if(type[which]==2)v.f=(float)value;else v.i=(int32_t)value;', setter)
        self.assertIn('*value=type[which]==2?(int)v.f:(int)v.i;', body(host, 'static int share_local(uint32_t ref,int which,int *value){'))
        init = body(host, 'void AW_MwscriptInit(void){')
        for hook in ('items=share_items', 'move=share_move', 'profit=share_profit', 'load=share_load', 'here=share_here'):
            self.assertIn('aw_cstrip_share.%s;' % hook, init)

    def test_a_move_changes_both_sides_and_the_profit(self):
        move = body(code('aw_mwhost.c'), 'static int share_move(unsigned reference,const char *id,int count,int put,const char **why){')
        self.assertIn('AW_ActorShareGive(a,reference,item.id,count)', move)
        self.assertIn('AW_ActorShareTake(a,reference,item.id,count)', move)
        # (DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's words end on every way out)
        self.assertIn('if(!AW_ItemAdd(&aw_state,item.id,count)){*why="capacity";AW_TX_CAUSE_END();return 0;}', move)
        self.assertIn('AW_InventoryUnequip(&aw_state,item.id);', move)
        self.assertIn('share_local_set(reference,SHARE_PROFIT,AW_CStripProfitAfter(profit,item.value,moved,put));', move)
        # only while the companion lives (a body's search moves through the same hook, BODY-SEARCH-NOT-ACTOR-RECORD-70)
        self.assertIn('if(share_here(reference) && share_local(reference,SHARE_PROFIT,&profit))', move)
        # no theft: nothing of the crime layer in a share's move
        self.assertNotIn('theft', move)
        self.assertNotIn('Stolen', move)

    def test_the_load_and_capacity(self):
        load = body(code('aw_mwhost.c'), 'static float share_load(unsigned reference,float *capacity){')
        self.assertIn('*capacity=AW_ActorStat(a,AWA_ATTRIBUTE+0)*(a->kind==1?5.0f:m.fEncumbranceStrMult);', load)
        self.assertIn('load=AW_ActorCarriedWeight(a);', load)


class ShareWindow(unittest.TestCase):
    def test_the_strip_as_a_share(self):
        strip = code('aw_cstrip.c')
        fill = body(strip, 'static void strip_fill(void){')
        # a share's and a body's side both come from the actor record (BODY-SEARCH-NOT-ACTOR-RECORD-70)
        self.assertIn('if(strip->share || strip->body)n=share_contents(items,AW_CONTAINER_ITEMS);', fill)
        self.assertIn('if(strip->share)share_state();', fill)
        draw = body(strip, 'void AW_CStripDraw(void){')
        # the load bar in Take All's place (the layout's rectangle, LOOT-WINDOW-LAYOUT-60), 8 rows high in its middle
        self.assertIn('if(!strip->share)AW_UIButton(b[0],b[1],b[2],b[3],"Take All"', draw)
        self.assertIn('AW_UIBar(b[0],by,b[2],8,1,', draw)
        self.assertIn('Q_snprintf(line,sizeof(line),"%s %d",strip->profit_word,strip->profit);', draw)
        self.assertIn('if(strip->ask){ask_draw();', draw)
        self.assertIn('if(!strip)share_later();', draw)
        key = body(strip, 'int AW_CStripKey(int key){')
        self.assertIn('if(strip->ask)return ask_key(key);', key)
        self.assertIn('if(strip->share && AW_CStripShareAsks(strip->has_profit,strip->profit)){ask_open();', key)
        ask = body(strip, 'static void ask_open(void){')
        self.assertIn('AW_MsgBoxOpen(strip->ask,text[0],buttons,2);', ask)
        # the question goes through the box pipeline's layout, buttons sized to their labels (the box's plan,
        # SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72: its two long labels one under the other, never over the frames)
        self.assertIn('AW_MsgBoxPlan(p,strip->ask->count,labels,AW_UIWidth,lh,widest,n,vid.width,vid.height);', strip)
        self.assertIn('lines=ask_frame(&plan,&shown);f=plan.frame;', strip)
        self.assertIn('if((i=AW_MsgBoxPlanButtonAt(&plan,mouse_x,mouse_y))>=0)strip->ask->selection=i;', strip)
        self.assertNotIn('AW_MsgBoxButtonRectSized', strip)
        # a share closes when its companion is no longer here alive
        self.assertIn('(strip->share && (!aw_cstrip_share.here || !aw_cstrip_share.here(strip->reference)))',
                      body(strip, 'static int strip_gone(void){'))

    def test_a_share_holds_no_container_data(self):
        opened = body(code('aw_cstrip.c'), 'static int strip_open_as(unsigned reference,const char *name,int owned,int side){')
        self.assertIn('if(side==STRIP_CONTAINER)AW_ContainerHold(reference);', opened)
        self.assertIn('if(!strip_open_as(reference,name?name:"",0,STRIP_SHARE))return 0;',
                      body(code('aw_cstrip.c'), 'int AW_CStripShareOpen(unsigned reference,const char *name){'))


if __name__ == '__main__':
    unittest.main()
