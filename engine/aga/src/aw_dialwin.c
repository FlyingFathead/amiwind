/* SPDX-License-Identifier: GPL-2.0-or-later
 * The dialogue window (DIALOGUE-57 step 3; docs/DIALOGUE_DESIGN.md "The window"): Talk (E) on an NPC with a dialogue
 * row opens it with the greeting; the topics the player knows and this NPC answers are listed on the right (the list
 * box rules of aw_listbox_rules.c: search as you type, Up/Down/PgUp/PgDn/Home/End, Enter, the mouse); a chosen
 * topic's answer goes into the conversation on the left under the topic's name, and the topics its text names become
 * known; Goodbye (the button, Escape or F10) ends it. Tab moves the keys to the conversation (Up/Down scroll it,
 * Left/Right choose a link, Enter asks it) and back. Drawn in the console font on the world windows' modal
 * (aw_worldui.c: the world waits), over plain black with no status bars behind it; messages are drawn over it.
 *
 *   +--------------------------------------------+
 *   |                 Fargoth                    |
 *   | Hello, outlander...         |[==50/100==]  |
 *   |                             | Find: _      |
 *   | [my trade]                  |  Persuasion  |
 *   | I work the fields...        |  Barter      |
 *   |                             |  ----------  |
 *   |                             |  Background  |
 *   |                             |  my trade    |
 *   |                             |   Goodbye    |
 *   +--------------------------------------------+
 *
 * The right column as the original's (DIALOGUE-WINDOW-LAYOUT-57; OpenMW 0.51 DialogueWindow): the disposition bar on
 * top (a person only), the special entries the speaker offers in the original's order (aw_dial_links.c
 * AW_DialSpecialEntries), a separator line, the topics, Goodbye at the bottom; the Find line is AmiWind's search as
 * you type (aw_listbox_rules.c).
 *
 * Memory: the table's resident index once per session (about 25 KB on Morrowind.esm) and the known-topic set (one
 * bit per topic); while a conversation is open, its buffer (AW_DIAL_BUFFER), the shown topics' names and the
 * conversation text; all freed when it ends. The file stays open while the conversation does.
 * The greeting is picked when the conversation opens (Greeting 0..9 of the table, with the derived disposition), its
 * links made known and its result script run; the known topics follow the set the scripts save (AddTopic, AWKT).
 */
#include "quakedef.h"
#include "aw_dial.h"
#include "aw_cast.h"
#include "aw_travel.h"
#include "aw_clock.h"
#include "aw_rest.h"        /* the training's two hours waited (AW_RestPass, TRANSACTIONS-AS-ORIGINAL-75) */
#include "aw_inventory.h"
#include "aw_were_rules.h"   /* the werewolf robe is never traded (WEREWOLF-BODY-63) */
#include "aw_listbox.h"
#include "aw_statswin.h"
#include "aw_tryalloc.h"
#include "aw_talk.h"
#include "aw_msgbox.h"
#include "aw_levelup.h"
#include "aw_dial_links.h"
#include "aw_pcstanding.h"
#include "aw_roll.h"
#include "aw_cstrip.h"       /* Companion Share opens the strip's share (DIALOGUE-COMPANION-SHARE-MISSING-68) */
#include "aw_screen.h"       /* DBG-SCREEN-REPORT-73: the window's part of the screen report */
#include "aw_soulgem.h"      /* the self-enchant page's sounds, words, gem and stats (ENCHANTING-61) */
#include "aw_effects.h"      /* the effects' fixed flags (EFFECT-FIXED-FLAGS-MISSING-73) */
#include "aw_spelllist.h"    /* an effect's line (AW_SpellEffectText) for the Enchanting window */
#include "aw_enchwin.h"      /* the Enchanting window (ENCHANT-WINDOW-73) */
#include "aw_fxrow.h"        /* its effect pictures and descriptions */
#include "aw_events.h"       /* dbg events: the journal notice's line (DBG-AUTODIALOGUE-73) */
#include "aw_autodial.h"     /* dbg autodialogue: what the window asked (AW_DialAsked, DBG-AUTODIALOGUE-73) */
float AW_LedgerGameHours(void);   /* aw_inventory.c: the game's hours now (a row picked, AUTODIAL-NO-SERVICE-ROW-STEP-76) */
#include "aw_menudelay.h"    /* dbg pointer at dbg menudelay's pace (DBG-MENUSPEED-75) */
#include "aw_barter.h"       /* dbg barter: a purchase worked with the window's keys (DBG-BARTER-BUY-BY-SCRIPT-75) */
#include "aw_barterwin.h"    /* the Barter window (BARTER-UI-ICONS-62) */
#include "aw_icons.h"        /* its cells' pictures (AW_IconLoadItem, AW_IconDrawFit) */
#include "aw_iteminfo.h"     /* its info box: the inventory's information lines (AW_ItemInfoCompose) */

#define BOX_X 8
#define BOX_Y 6
#define BOX_W 304
#define BOX_H 188
#define PAD 6
#define LIST_W 104                  /* the topic column: 12 characters */
#define HISTORY 6144                /* the conversation text kept while it is open (oldest paragraphs dropped) */
#define PARAS 48                    /* its paragraphs (oldest dropped) */
#define PARA_SPANS 24               /* the links kept per paragraph */
#define HITS 48                     /* the links on screen this frame (clicks, Tab) */
#define NAME_CHARS 32
typedef struct {short start,len;unsigned char heading,spans;aw_dial_span_t span[PARA_SPANS];} para_t;
typedef aw_dial_hit_t hit_t;

static const char path[]="dialogue.lut";
static aw_dial_t table;
static unsigned char *resident,*known;
/* DIALOGUE-LINKS-62: the topics a word in the text links to now, one bit per table topic (OpenMW DialogueWindow seeds
 * its keyword search with the topic list only: the topics the player knows that this speaker answers); a builder
 * span to any other topic is drawn and clicked as plain text */
static unsigned char *linkable;
static int link_on(int topic){return AW_DialLinkOn(linkable,(int)table.topics,topic);}
static int loaded;                  /* 0 not tried, 1 usable, -1 unavailable (logged once) */

static int active,row,listed,scroll,disposition;
static aw_dial_facts_t facts;      /* the speaker's disposition facts while the conversation is open */
/* the list's fixed entries above the topics (negative codes in list[]) and the persuasion page */
#define CODE_PERSUASION (-1)
#define CODE_BACK (-2)
#define CODE_TRAVEL (-3)
#define CODE_SEPARATOR (-3500)     /* DIALOGUE-WINDOW-LAYOUT-57: the divider row between the special entries and the topics: empty,
                                      * inert, the arrows step over it, drawn as a line across the middle of its row */
#define CODE_SERVICE(k) (-30-(k))     /* k an index of services_shown[] */
/* DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70): Companion Share, the last entry for a companion (aw_dial_links.c
 * AW_DialCompanionOffer); choosing it ends the conversation and the share window opens once the window has gone
 * (aw_cstrip.c AW_CStripShareLater). Its word is the game's sCompanionShare (Tribunal's and Bloodmoon's, through
 * levelup/settings.txt), read once, with the first conversation. */
#define CODE_COMPANION (-3600)
static int share_after;
static char companion_word[48];
/* PERSUASION-BROKEN-62: the persuasion rows had -10..-15, the codes the enchanting page took later
 * (CODE_EN_ITEM -10 ... CODE_EN_BUY -15), and ask() tests those first: Admire opened the item page, Intimidate the
 * gem page, Taunt changed a style, the bribes added, removed or bought. Every list code range is now apart
 * (tests/test_dialwin_codes.py checks it). */
#define CODE_ACTION(k) (-900-(k))
static int mode,fight_started,travel_after;
static unsigned long services;      /* the speaker's service flags (AW_DialServices), read when the conversation opens */
/* the service entries in OpenMW's order (DialogueWindow::updateTopicsPane), Travel between Spells and Spellmaking */
static const unsigned long services_mask[]={AW_DIAL_SERVICE_BARTER,AW_DIAL_SERVICE_SPELLS,0,AW_DIAL_SERVICE_SPELLMAKING,
                                            AW_DIAL_SERVICE_ENCHANTING,AW_DIAL_SERVICE_TRAINING,AW_DIAL_SERVICE_REPAIR};
static const char *const services_shown[]={"Barter","Spells","Travel","Spellmaking","Enchanting","Training","Repair"};
#define SERVICE_TRAVEL 2
#define SERVICE_TRAINING 5
/* DIALOGUE-WINDOW-LAYOUT-57: the speaker is a person (an NPC record), read when the conversation opens; a creature
 * (aw_scene.c aw_actor_creature: its slot's creature flag) gets no disposition bar and no Persuasion (OpenMW 0.51
 * DialogueWindow::updateDisposition and updateTopicsPane read isNpc) */
extern int (*aw_actor_creature)(edict_t *e);
static int person=1;
#define CODE_TRAIN(k) (-50-(k))      /* the training page's rows: k an index of train_skill[] */
static const char *const skill_names[AW_DIAL_SKILLS]={"Block","Armorer","Medium Armor","Heavy Armor","Blunt Weapon",
    "Long Blade","Axe","Spear","Athletics","Enchant","Destruction","Alteration","Illusion","Conjuration","Mysticism",
    "Restoration","Alchemy","Unarmored","Security","Sneak","Acrobatics","Light Armor","Short Blade","Marksman",
    "Mercantile","Speechcraft","Hand-to-hand"};
static int train_count,train_skill[3],train_price[3];static float train_npc[AW_DIAL_SKILLS];
static char train_label[3][48];
static int leave_after;
static int self_enchant;   /* ENCHANTING-61: the enchant page opened from a filled gem, the player the enchanter */
#define SERVICE_SPELLS 1
#define SERVICE_BARTER 0
#define SERVICE_REPAIR 6
/* the result scripts' Choice and Goodbye (OpenMW 0.51 DialogueWindow; after Goodbye only the Goodbye button is left).
 * DIALOGUE-CHOICES-62: the choices are rows in the conversation text under the last answer, picked by a click or by
 * Up/Down and Enter (aw_dial_links.c AW_DialChoiceAt / AW_DialChoiceStep), never by typed letters (the topic list's
 * search picked "Fine." for a typed "n"); while they are open the topic list, the links, Goodbye and Escape are
 * refused (OpenMW onSelectListItem and exit() while isInChoice). The pick sets the Choice value and the same topic is
 * searched again from its first answer with every filter (gold carried, items, journal, disposition: aw_dial.c
 * AW_DialAnswer, OpenMW DialogueManager::questionAnswered). The three masters' longest option is 197 characters
 * (Morrowind.esm 115), the most options of one call 9 (docs/dialogue-choices.json, tools/dialogue_choices.py); the
 * rows take 2 KB for the session. */
#define CHOICES 10
#define CHOICE_CHARS 200
#define RESULT_TEXT 3072             /* the longest result text of the three masters is far shorter */
#define CODE_CHOICE(k) (-800-(k))
static int choice_count,choice_number[CHOICES],choice_topic=-1,goodbye_only,choice_focus=-1;
static char choice_text[CHOICES][CHOICE_CHARS];
/* DIALOGUE-GOODBYE-BLOCKED-HINT-67: while a Choice is open (an answer waiting for its Continue row, or a question)
 * Goodbye is drawn greyed out with the topics, as OpenMW 0.51 disables its Goodbye button and topic list then
 * (DialogueWindow::updateTopicsPane: goodbyeEnabled = !isInChoice || mGoodbye); choosing it anyway (the button or
 * Escape) shows this hint over the window for a message's time (AW_MsgBoxSeconds: OpenMW's fMessageTimePerChar), an
 * AmiWind addition (the maintainer's request; the original and OpenMW show nothing). */
#define CONTINUE_FIRST "Continue the conversation first."
static double hint_until;
extern int aw_worldui_panel_holds_escape;   /* aw_worldui.c: Esc goes to the open panel, which does not close */
#define SERVICE_SPELLMAKING 3
/* Spellmaking (OpenMW SpellCreationDialog): page 7 the spell being made, page 8 the effects to add */
#define CODE_SM_NAME (-5)
#define CODE_SM_ADD (-6)
#define CODE_SM_REMOVE (-7)
#define CODE_SM_BUY (-8)
#define CODE_SM_EFFECT(k) (-200-(k))   /* one of the spell's effects: k its index (it becomes the one edited) */
#define CODE_SM_FIELD(k) (-220-(k))    /* a field of the edited effect: 0 magnitude min, 1 max, 2 duration, 3 area, 4 range */
#define CODE_SM_PICK(k) (-300-(k))     /* an effect the player may add: k an index of sm_known[] */
#define SM_KNOWN 48
static aw_made_spell_t *sm;static aw_spell_effect_t *sm_known;static int sm_known_count,sm_edit;
static char (*sm_label)[64];          /* labels: 0 name, 1..8 effects, 9..13 fields, 14 buy, 16.. picks */
#define SM_LABELS (16+SM_KNOWN)
/* Enchanting (OpenMW EnchantingDialog): page 9 the enchantment being made, 10 the item, 11 the soul gem, 12 an effect */
#define SERVICE_ENCHANTING 4
#define CODE_EN_NAME (-9)
#define CODE_EN_ITEM (-10)
#define CODE_EN_GEM (-11)
#define CODE_EN_STYLE (-12)
#define CODE_EN_ADD (-13)
#define CODE_EN_REMOVE (-14)
#define CODE_EN_BUY (-15)
#define CODE_EN_EFFECT(k) (-400-(k))
#define CODE_EN_FIELD(k) (-420-(k))
#define CODE_EN_PICKITEM(k) (-500-(k))
#define CODE_EN_PICKGEM(k) (-600-(k))
#define CODE_EN_PICK(k) (-700-(k))
#define EN_ITEMS 24
static aw_made_item_t *en;static int en_item=-1,en_gem=-1,en_edit=-1,en_items,en_points[EN_ITEMS],en_kind[EN_ITEMS];
static aw_dial_ware_t *en_wares;static char (*en_label)[64];   /* 0 name 1 item 2 gem 3 style 4..11 effects 12..16 fields
                                                                * 17 buy 18 info 20.. items 44.. gems */
#define EN_LABELS (44+64)
/* ENCHANT-WINDOW-73: the Enchanting window (aw_enchwin.c) over page 9: it draws the page full screen and takes its input;
 * what the player chose is carried out here by the page's own logic (en_*). Its pickers take the place of pages 10 to
 * 12, which stay as the page's fallback when the window's memory is not there. */
static aw_enchwin_t *ew;static aw_ew_view_t *ew_view;static struct ew_pics_s *ew_pics;
static int ew_on(void);static void ew_draw(void);static int ew_key(int k,int mouse_x,int mouse_y);
static void ew_dragged(int mouse_x,int mouse_y);static void en_view(void);static void ew_open(void);
/* BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: the barter pages hold 256 rows (32 before: Jobasha's own wares are 68 kinds
 * and Codus Callonus's 39, by the UESP pages of their wares, so a bookseller's page lost rows; a merchant's containers
 * add theirs). Their codes moved to -1000 and down, apart from every other list (tests/test_persuasion_62.py). The rows
 * live with the pages (wares and their labels from the heap while a conversation is open, the three numbers a row in
 * the program: 3 KB). */
#define WARE_ROWS 256
#define CODE_WARE(k) (-1000-(k))     /* a ware row: k an index of wares[] (the Repair page's since BARTER-UI-ICONS-62) */
static aw_dial_ware_t *wares;static int ware_count,ware_price[WARE_ROWS],ware_max[WARE_ROWS],ware_now[WARE_ROWS];static char (*ware_label)[64];
/* BARTER-UI-ICONS-62: the Barter window (aw_barterwin.c, docs/BARTER_WINDOW.md) over page 4, its own screen: the
 * merchant's things and the player's in two icon grids, the offer of OpenMW's trade window; it draws and takes the keys
 * while it is open, the trade is carried out here (bw_offer). Its memory is heap while it is open (bw_open, freed by
 * bw_free): the window and its view, both sides' things (AW_BW_ROWS each) with the row and kind each trade needs, and
 * the 24 cells' pictures. Before it, page 4 and 5 were rows of the topic column with one thing an offer. */
static aw_barterwin_t *bwin;static aw_bw_view_t *bview;static aw_bw_item_t *bitem[AW_BW_SIDES];
/* a thing's aw_dial_ware_t fields the window has not; BARTER-SELL-PAGE-HIDES-WORN-KIND-75: of the player's worn copies,
 * WORN as listed (1 a slot each, 2 the ammunition's stack), OFF the copies taken off as offered, SERIAL the copy a sale
 * takes (aw_inventory.c AW_InventoryTakeOffOne), WEAR the worn copy's condition (its info box) */
typedef struct {short row;unsigned char category,worn;short off;unsigned long serial;float wear;} bw_extra_t;
int AW_InventoryWornCopies(const aw_state_t *s,const char *id,float *condition,int *stack);   /* aw_inventory.c */
int AW_InventoryTakeOffOne(aw_state_t *s,const char *id,uint32_t *serial);                    /* (not in its header) */
void AW_CombatEquipmentStore(void);void AW_CombatEquipmentChanged(void);                       /* aw_combat.h */
static bw_extra_t *bextra[AW_BW_SIDES];
static struct bw_pics_s {aw_icon_t cell[AW_BW_SIDES*AW_BW_CELLS];} *bw_pics;
/* the info box's lines and effect icons of the last thing it described (read again only when the thing changes) */
static struct bw_info_s {
    int side,k;aw_bw_info_t info;
    unsigned char icon[AW_ITEMINFO_EFFECTS][AW_ITEMINFO_FX_PIXELS],ok[AW_ITEMINFO_EFFECTS];
} *bw_cache;
static int bw_on(void);static void bw_draw(void);static int bw_key(int k,int mouse_x,int mouse_y);
static void bw_dragged(int mouse_x,int mouse_y);static void bw_open(void);static void bw_free(void);
#define SPELL_ROWS 24
#define CODE_SPELL(k) (-60-(k))      /* the spells page's rows: k an index of sale_spell[] */
static int sale_count,sale_spell[SPELL_ROWS],sale_cost[SPELL_ROWS],sale_price[SPELL_ROWS];
static char sale_name[SPELL_ROWS][48],sale_label[SPELL_ROWS][64];
static char *ui_texts;              /* the window's words from the table (AW_DialUiTexts), while a conversation is open */
static const char *T(int i,const char *fallback){
    const char *s=ui_texts?ui_texts+AW_DIAL_UI_TEXT*i:NULL;
    return s && *s?s:fallback;
}
static const int service_text[]={AW_DIAL_TEXT_BARTER,AW_DIAL_TEXT_SPELLS,AW_DIAL_TEXT_TRAVEL,AW_DIAL_TEXT_SPELLMAKING,
                                 AW_DIAL_TEXT_ENCHANTING,AW_DIAL_TEXT_TRAINING,AW_DIAL_TEXT_REPAIR};             /* a service is done and the conversation ends with it (training) */
#define SERVICES 7                    /* 0 the topics, 1 the persuasion page */
static const char *const actions[AW_PERSUADE_KINDS]={"Admire","Intimidate","Taunt","Bribe 10 Gold","Bribe 100 Gold",
                                                     "Bribe 1000 Gold"};
static const char *const answer_topic[AW_PERSUADE_KINDS]={"admire","intimidate","taunt","bribe","bribe","bribe"};
static const int bribe_gold[AW_PERSUADE_KINDS]={0,0,0,10,100,1000};
/* OpenMW's bookkeeping of a conversation's disposition (DialogueManager): the speaker's own disposition when it opened,
 * now (with the temporary changes) and the permanent change, written back at Goodbye */
static int original_base,current_base,permanent_change;
static char speaker_record[64];static unsigned long speaker_reference;
static edict_t *speaker;
static FILE *file;
static long file_start,file_size;
static unsigned char *buffer;
static char *names,*history;        /* names: NAME_CHARS per topic of the NPC's row */
static int history_len,nparas,nhits,focus=-1;   /* focus: the keyboard-chosen link (an index into hits), -1 none */
/* DIALOGUE-ARROWS-MOVE-POINTER-60: the pane the keys work in (Tab switches): 0 the topic list (Up/Down move the
 * highlighted topic or answer, Enter picks it), 1 the conversation text (Up/Down scroll it, Left/Right choose a link,
 * Enter asks it). The focused pane is framed. */
#define PANE_LIST 0
#define PANE_TEXT 1
static int pane;
static para_t *paras;
static hit_t hits[HITS];
static aw_dial_conv_t conv;
static aw_glut_state_t state;
static aw_listbox_t box;
static int list[AW_DIAL_MAX_TOPICS],shown[AW_DIAL_MAX_TOPICS];

static int load(void) {
    FILE *f=NULL;long size,resident_size;unsigned char header[AW_DIAL_HEADER];
    if(loaded)return loaded>0;
    loaded=-1;
    size=COM_FOpenFile((char *)path,&f);
    if(size<AW_DIAL_HEADER || !f){if(f)fclose(f);Con_DPrintf("Dialogue: %s not in this build\n",path);return 0;}
    if(fread(header,1,AW_DIAL_HEADER,f)!=AW_DIAL_HEADER || (resident_size=AW_DialResidentSize(header,size))<0){
        int version;const char *why=AW_DialRefusal(header,size,&version);
        fclose(f);
        if(version && version!=AW_DIAL_VERSION)
            Con_Printf("Dialogue: %s is format version %d, this engine reads version %d: no dialogue (rebuild the image)\n",
                       path,version,AW_DIAL_VERSION);
        else Con_Printf("Dialogue: %s refused (%s): no dialogue\n",path,*why?why:"short file");
        return 0;
    }
    if(!(resident=(unsigned char *)AW_TryMalloc((size_t)resident_size))){fclose(f);Con_Printf("Dialogue: no memory for %ld bytes\n",resident_size);return 0;}
    memcpy(resident,header,AW_DIAL_HEADER);
    if((long)fread(resident+AW_DIAL_HEADER,1,(size_t)(resident_size-AW_DIAL_HEADER),f)!=resident_size-AW_DIAL_HEADER ||
       !AW_DialOpen(&table,resident,resident_size,size) ||
       !(known=(unsigned char *)AW_TryMalloc((size_t)AW_DialKnownBytes(&table)))){
        fclose(f);free(resident);resident=NULL;memset(&table,0,sizeof(table));Con_Printf("Dialogue: %s is damaged (its sections do not add up to the file): no dialogue\n",path);return 0;
    }
    fclose(f);
    file_size=size;
    AW_DialKnownStart(&table,known);
    if((linkable=(unsigned char *)AW_TryMalloc((size_t)(table.topics/8+1)))!=NULL)memset(linkable,0,(size_t)(table.topics/8+1));
    Con_DPrintf("Dialogue: %ld topics, %ld NPC rows, %ld bytes resident\n",table.topics,table.npcs,resident_size);
    loaded=1;
    return 1;
}
static unsigned long file_reads;   /* DIALOGUE-CLOSE-FRAME-FREEZE-59: reads of the dialogue table per open phase */
static int read_disk(void *user,long offset,void *out,long bytes) {
    (void)user;file_reads++;
    if(!file || offset<0 || bytes<0 || fseek(file,file_start+offset,SEEK_SET))return 0;
    return bytes==0 || (long)fread(out,1,(size_t)bytes,file)==bytes;
}
/* DIALOGUE-CLOSE-FRAME-FREEZE-59: the conversation's reads go through a block cache (aw_dial.c), made fresh at each
 * open; the open read every list item, entry and condition row of the speaker one seek at a time (about 6 s on FS-UAE
 * at 32 MB Fast). `dbg npcs talkcache off` reads straight from the file again, for a like-for-like measurement. */
static aw_dial_cache_t *read_cache;static int read_cache_on=1;
void AW_DialWindowReadCache(int on){read_cache_on=on;Con_Printf("Dialogue: read cache %s\n",on?"on":"off");}
static int read_file(void *user,long offset,void *out,long bytes) {
    if(read_cache_on && read_cache && file)return AW_DialCacheRead(read_cache,offset,out,bytes);
    return read_disk(user,offset,out,bytes);
}
/* The known topics saved with the game (DIALOGUE-COMPLETE-58): the scripts keep them by their topic rows (AddTopic;
 * the save's AWKT, aw_mwhost.c); TOPIC_MAP (2 bytes per table topic, made once, with the file open) gives each Topic
 * kind topic its row by name. Each conversation opens with the set the scripts hold (a loaded game, AddTopic since);
 * a topic learned here joins it. Without the scripts' file: this session's set only, as before. */
int AW_MwscriptTopicKnown(int row);
void AW_MwscriptTopicLearn(int row);
int AW_MwscriptTopicHashes(unsigned long *out,int max);
static unsigned short *topic_map;static int map_state;   /* 0 not tried, 1 made, -1 none */
static void topics_sync(void) {
    if(!map_state){
        unsigned long *hashes;int rows=AW_MwscriptTopicHashes(NULL,0);
        if(rows<=0)return;           /* the scripts' file not loaded (yet): tried again at the next conversation */
        map_state=-1;
        if(rows>0 && rows<(int)AW_DIAL_NO_ROW && (hashes=(unsigned long *)AW_TryMalloc(sizeof(unsigned long)*(size_t)rows))!=NULL){
            if((rows=AW_MwscriptTopicHashes(hashes,rows))>0 &&
               (topic_map=(unsigned short *)AW_TryMalloc(sizeof(unsigned short)*(size_t)(table.topics>0?table.topics:1)))!=NULL){
                int mapped=AW_DialTopicMap(&table,read_file,NULL,hashes,rows,topic_map);
                if(mapped>0){map_state=1;Con_DPrintf("Dialogue: %d topics follow the saved known-topic set\n",mapped);}
                else{free(topic_map);topic_map=NULL;}
            }
            free(hashes);
        }
    }
    if(map_state>0)AW_DialKnownSync(&table,known,topic_map,AW_MwscriptTopicKnown);
}
static void know(int topic) {
    AW_DialKnow(&table,known,topic);
    if(map_state>0 && topic>=0 && topic<table.topics && topic_map[topic]!=(unsigned short)AW_DIAL_NO_ROW)AW_MwscriptTopicLearn(topic_map[topic]);
}
static void read_string(long at,char *out,int capacity) {
    int n;
    out[0]=0;
    if(at<0 || !file || fseek(file,file_start+at,SEEK_SET))return;
    n=(int)fread(out,1,(size_t)(capacity-1),file);
    out[n<0?0:n]=0;
}

/* the conversation: paragraphs in one text block, a heading paragraph is a topic's name, each with its link spans */
static void drop_oldest(void) {
    int i,cut=paras[0].len;
    memmove(history,history+cut,(size_t)(history_len-cut));history_len-=cut;
    memmove(paras,paras+1,sizeof(para_t)*(size_t)(nparas-1));nparas--;
    for(i=0;i<nparas;i++)paras[i].start=(short)(paras[i].start-cut);
}
/* TOOLKIT-LIVE-TEST-VIEW-73, dbg watchpace (aw_watchpace.c): the words the conversation has shown since boot (only
 * growing); the words new since a scripted press are its reading pause */
static unsigned long words_shown;
unsigned long AW_DialWindowWords(void);
unsigned long AW_DialWindowWords(void){return words_shown;}
static void count_words(const char *text,int len) {
    int i,in=0;
    for(i=0;i<len;i++){
        if((unsigned char)text[i]>' '){if(!in)words_shown++;in=1;}
        else in=0;
    }
}
static void append_spans(const char *text,int heading,const aw_dial_span_t *spans,int n) {
    int len=(int)strlen(text),k;para_t *p;
    if(len>HISTORY/2)len=HISTORY/2;
    while(nparas && (history_len+len>HISTORY || nparas>=PARAS))drop_oldest();
    p=&paras[nparas++];
    p->start=(short)history_len;p->len=(short)len;p->heading=(unsigned char)heading;p->spans=0;
    memcpy(history+history_len,text,(size_t)len);history_len+=len;
    count_words(text,len);
    for(k=0;k<n && p->spans<PARA_SPANS;k++)
        if(spans[k].offset+spans[k].length<=len)p->span[p->spans++]=spans[k];
    scroll=0;focus=-1;                                         /* show the newest */
}
static void append(const char *text,int heading) {append_spans(text,heading,NULL,0);}
#define PARA_MESSAGE 2              /* a paragraph's kind: 0 text, 1 a topic's heading, 2 a message box (notify colour) */
void AW_DialWindowMessage(const char *text){if(active && text && text[0])append(text,PARA_MESSAGE);}

static int char_w(void){int w=AW_ConsoleCharWidth();return w<1?8:w;}
static int char_h(void){int h=AW_ConsoleCharHeight();return h<1?8:h;}
static int row_h(void){return char_h()+2;}
/* the row under the title bar and its thin line (the line is at BOX_Y+16): the disposition bar and the conversation text
 * start 3 pixels below the old row so the line no longer cuts the text's first row (DIALOGUE-WINDOW-LAYOUT-57) */
static int bar_y(void){return BOX_Y+PAD+char_h()+7;}
static int body_y(void){return bar_y()+char_h()+8;}
/* DIALOGUE-WINDOW-LAYOUT-57: the disposition bar is the right column's top row (the original's), so the conversation
 * text on the left starts on that row: two more text rows than when the bar ran across the whole window */
static int text_y(void){return bar_y();}
static int list_x(void){return BOX_X+BOX_W-PAD-LIST_W;}
/* the first entry stands 3 pixels lower than before: a gap between the Find line and the first row (Persuasion), as the
 * original leaves one (DIALOGUE-WINDOW-LAYOUT-57) */
static int list_y(void){return body_y()+char_h()+9;}
static int button_y(void){return BOX_Y+BOX_H-PAD-row_h();}
static int list_rows(void){int r=(button_y()-4-list_y())/row_h();return r<1?1:r;}
static int text_cols(void){return (list_x()-8-(BOX_X+PAD))/char_w();}
static int text_rows(void){return (BOX_Y+BOX_H-PAD-text_y())/row_h();}

static void text(int x,int y,const char *s,int right){
    int w=char_w();
    for(;s && *s && x+w<=right;s++,x+=w)AW_ConsoleCharacter(x,y,(unsigned char)*s);
}
static const char *label(void *ctx,int r){
    int k;(void)ctx;
    if(r<0 || r>=listed || list[r]==CODE_SEPARATOR)return "";
    if(list[r]==CODE_PERSUASION)return T(AW_DIAL_TEXT_PERSUASION,"Persuasion");
    if(list[r]==CODE_BACK)return T(AW_DIAL_TEXT_BACK,"Back");
    if(list[r]==CODE_TRAVEL)return T(AW_DIAL_TEXT_TRAVEL,"Travel");
    if(list[r]==CODE_COMPANION)return companion_word[0]?companion_word:"Companion Share";
    if(en_label){
        if(list[r]==CODE_EN_NAME)return en_label[0];
        if(list[r]==CODE_EN_ITEM)return en_label[1];
        if(list[r]==CODE_EN_GEM)return en_label[2];
        if(list[r]==CODE_EN_STYLE)return en_label[3];
        if(list[r]==CODE_EN_ADD)return "+";
        if(list[r]==CODE_EN_REMOVE)return "-";
        if(list[r]==CODE_EN_BUY)return en_label[17];
        if(list[r]<=CODE_EN_EFFECT(0) && list[r]>CODE_EN_EFFECT(AW_MADE_EFFECTS))return en_label[4+CODE_EN_EFFECT(0)-list[r]];
        if(list[r]<=CODE_EN_FIELD(0) && list[r]>CODE_EN_FIELD(5))return en_label[12+CODE_EN_FIELD(0)-list[r]];
        if(list[r]<=CODE_EN_PICKITEM(0) && list[r]>CODE_EN_PICKITEM(EN_ITEMS))return en_label[20+CODE_EN_PICKITEM(0)-list[r]];
        if(list[r]<=CODE_EN_PICKGEM(0) && list[r]>CODE_EN_PICKGEM(64))return en_label[44+CODE_EN_PICKGEM(0)-list[r]];
        if(list[r]<=CODE_EN_PICK(0) && list[r]>CODE_EN_PICK(SM_KNOWN) && sm_label)return sm_label[16+CODE_EN_PICK(0)-list[r]];
    }
    if(sm_label){
        if(list[r]==CODE_SM_NAME)return sm_label[0];
        if(list[r]==CODE_SM_ADD)return "+";
        if(list[r]==CODE_SM_REMOVE)return "-";
        if(list[r]==CODE_SM_BUY)return sm_label[14];
        if(list[r]<=CODE_SM_EFFECT(0) && list[r]>CODE_SM_EFFECT(AW_MADE_EFFECTS))return sm_label[1+CODE_SM_EFFECT(0)-list[r]];
        if(list[r]<=CODE_SM_FIELD(0) && list[r]>CODE_SM_FIELD(5))return sm_label[9+CODE_SM_FIELD(0)-list[r]];
        if(list[r]<=CODE_SM_PICK(0) && list[r]>CODE_SM_PICK(SM_KNOWN))return sm_label[16+CODE_SM_PICK(0)-list[r]];
    }
    if(list[r]<=CODE_WARE(0) && list[r]>CODE_WARE(WARE_ROWS))return ware_label?ware_label[CODE_WARE(0)-list[r]]:"";
    if(list[r]<=CODE_TRAIN(0) && list[r]>CODE_TRAIN(3))return train_label[CODE_TRAIN(0)-list[r]];
    if(list[r]<=CODE_SPELL(0) && list[r]>CODE_SPELL(SPELL_ROWS))return sale_label[CODE_SPELL(0)-list[r]];
    if(list[r]<=CODE_SERVICE(0) && list[r]>CODE_SERVICE(SERVICES))return T(service_text[CODE_SERVICE(0)-list[r]],services_shown[CODE_SERVICE(0)-list[r]]);
    if(list[r]<=CODE_ACTION(0) && list[r]>CODE_ACTION(AW_PERSUADE_KINDS))return T(AW_DIAL_TEXT_ADMIRE+CODE_ACTION(0)-list[r],actions[CODE_ACTION(0)-list[r]]);
    if((k=AW_DialFind(&conv,list[r]))<0)return "";
    return names+NAME_CHARS*k;
}
/* Exhausted topics (OpenMW DialogueWindow::updateTopicFormat via the journal): the answer this NPC would give now is
 * on its topic's journal page already, and none of the topics it names is unknown to the player. Drawn dimmer, still
 * chosen as any topic. Worked out once per list (the spans read the answer from disk), not per drawn frame. */
static unsigned char spent[AW_DIAL_MAX_TOPICS];
static int answers_topic(int topic);
/* TOPIC-COLOURS-62: OpenMW's topic colours (DialogueWindow::updateTopicFormat, settings "color topic enable"): a
 * "specific" topic (the answer this speaker gives now names this actor) and an "exhausted" one, specific first. One
 * switch, the cvar aw_dialogue_topic_colours (console word aw_topic_colours, Options "Topic colours"), on by default
 * (OpenMW's default is off). */
static cvar_t topic_colours={"aw_dialogue_topic_colours","1",true};
int AW_DialTopicColours(void){return topic_colours.value!=0;}
void AW_DialTopicColoursToggle(void){Cvar_SetValue(topic_colours.name,AW_DialTopicColours()?0:1);}
#define TOPIC_SPENT 1
#define TOPIC_SPECIFIC 2
static int topic_spent(int topic){
    int refused=0,answer,i,n;aw_dial_span_t spans[PARA_SPANS];
    if(!AW_DialTopicColours() || AW_DialTopicKind(&table,topic)!=AW_DIAL_KIND_TOPIC)return 0;
    if((answer=AW_DialPick(&conv,topic,&state,&refused))<0 || refused)return 0;
    if(conv.answer[answer].flags&AW_DIAL_ENTRY_ACTOR)return TOPIC_SPECIFIC;
    if(!AW_DialHeardHas((int)conv.answer[answer].entry))return 0;
    n=AW_DialSpans(&conv,answer,read_file,NULL,spans,PARA_SPANS);
    /* an unknown topic it names counts only when this speaker answers it (OpenMW: mActorKnownTopics) */
    for(i=0;i<n;i++)if(!AW_DialKnows(&table,known,spans[i].topic) && answers_topic(spans[i].topic))return 0;
    return TOPIC_SPENT;
}
static unsigned long layout_gen;   /* DBG-AUTODIALOGUE-73: the list's layout generation, one more at every refresh */
static void refresh(void){
    int keep=AW_ListBoxSelected(&box),at=keep>=0 && keep<listed?list[keep]:-99,i,j,topics_at=-1;
    layout_gen++;
    /* DIALOGUE-CHOICES-62: an open Choice keeps the topic list where it is (drawn dim, refused); its rows are in the
     * text (history_lines) */
    if(active)aw_worldui_panel_holds_escape=choice_count>0;
    /* ENCHANT-WINDOW-73: the Enchanting window takes Esc too (its picker or editor closes, then the window) */
    if(active && ew_on())aw_worldui_panel_holds_escape=1;
    /* BARTER-UI-ICONS-62, BARTER-ESCAPE-CLOSES-WHOLE-TALK-75: the Barter window takes Esc: it goes back to the
     * conversation's topics, the next Esc ends the conversation (OpenMW exitCurrentGuiMode: GM_Barter, then the dialogue) */
    if(active && bw_on())aw_worldui_panel_holds_escape=1;
    if(goodbye_only){listed=0;}
    else if(mode==1){
        for(i=0;i<AW_PERSUADE_KINDS;i++)list[i]=CODE_ACTION(i);
        list[AW_PERSUADE_KINDS]=CODE_BACK;listed=AW_PERSUADE_KINDS+1;
    }else if(mode==2){
        for(i=0;i<train_count;i++)list[i]=CODE_TRAIN(i);
        list[train_count]=CODE_BACK;listed=train_count+1;
    }else if(mode==7 && sm){
        int k=0;
        list[k++]=CODE_SM_NAME;
        for(i=0;i<sm->effects;i++){
            list[k++]=CODE_SM_EFFECT(i);
            if(i==sm_edit)for(j=0;j<5;j++)list[k++]=CODE_SM_FIELD(j);
        }
        if(sm->effects<AW_MADE_EFFECTS)list[k++]=CODE_SM_ADD;
        if(sm->effects>0)list[k++]=CODE_SM_REMOVE;
        list[k++]=CODE_SM_BUY;list[k++]=CODE_BACK;listed=k;
    }else if(mode==9 && en){
        int k=0;
        list[k++]=CODE_EN_NAME;list[k++]=CODE_EN_ITEM;list[k++]=CODE_EN_GEM;list[k++]=CODE_EN_STYLE;
        for(i=0;i<en->effects;i++){
            list[k++]=CODE_EN_EFFECT(i);
            if(i==en_edit)for(j=0;j<5;j++)list[k++]=CODE_EN_FIELD(j);
        }
        if(en->effects<AW_MADE_EFFECTS)list[k++]=CODE_EN_ADD;
        if(en->effects>0)list[k++]=CODE_EN_REMOVE;
        list[k++]=CODE_EN_BUY;list[k++]=CODE_BACK;listed=k;
    }else if(mode==10){
        for(i=0;i<en_items;i++)list[i]=CODE_EN_PICKITEM(i);
        list[en_items]=CODE_BACK;listed=en_items+1;
    }else if(mode==11){
        for(i=0;i<AW_GemCount() && i<64;i++)list[i]=CODE_EN_PICKGEM(i);
        list[i]=CODE_BACK;listed=i+1;
    }else if(mode==12){
        for(i=0;i<sm_known_count;i++)list[i]=CODE_EN_PICK(i);
        list[sm_known_count]=CODE_BACK;listed=sm_known_count+1;
    }else if(mode==8){
        for(i=0;i<sm_known_count;i++)list[i]=CODE_SM_PICK(i);
        list[sm_known_count]=CODE_BACK;listed=sm_known_count+1;
    }else if(mode==6){
        for(i=0;i<ware_count;i++)list[i]=CODE_WARE(i);
        list[ware_count]=CODE_BACK;listed=ware_count+1;
    }else if(mode==4){
        listed=0;   /* BARTER-UI-ICONS-62: the Barter window holds the screen and the keys; no rows under it */
    }else if(mode==3){
        for(i=0;i<sale_count;i++)list[i]=CODE_SPELL(i);
        list[sale_count]=CODE_BACK;listed=sale_count+1;
    }else{
        /* DIALOGUE-WINDOW-LAYOUT-57: the special entries in the original's order, each only when this speaker offers
         * it (aw_dial_links.c AW_DialSpecialEntries), then the topics; the separator line is drawn under the last
         * entry (draw). The service SERVICE_* and its window as before. DIALOGUE-COMPANION-SHARE-MISSING-68: Companion
         * Share last, while the speaker's script holds its "companion" local not 0, asked again at every refresh (a
         * result's "Set Companion to 1", Calvus Horatius' contract, offers it at once: OpenMW setKeywords) */
        static const int special_code[AW_DIAL_SPECIALS]={CODE_PERSUASION,CODE_SERVICE(SERVICE_BARTER),
            CODE_SERVICE(SERVICE_SPELLS),CODE_TRAVEL,CODE_SERVICE(SERVICE_SPELLMAKING),CODE_SERVICE(SERVICE_ENCHANTING),
            CODE_SERVICE(SERVICE_TRAINING),CODE_SERVICE(SERVICE_REPAIR),CODE_COMPANION};
        int fixed=0,special[AW_DIAL_SPECIALS],n;unsigned offers=AW_DIAL_OFFER(AW_DIAL_SPECIAL_PERSUASION);
        long companion=0;
        for(i=0;i<SERVICES;i++){
            static const int special_of[SERVICES]={AW_DIAL_SPECIAL_BARTER,AW_DIAL_SPECIAL_SPELLS,AW_DIAL_SPECIAL_TRAVEL,
                AW_DIAL_SPECIAL_SPELLMAKING,AW_DIAL_SPECIAL_ENCHANTING,AW_DIAL_SPECIAL_TRAINING,AW_DIAL_SPECIAL_REPAIR};
            if(i==SERVICE_TRAVEL?AW_SceneTravelOffers(speaker)!=0:(services&services_mask[i])!=0)
                offers|=AW_DIAL_OFFER(special_of[i]);
        }
        offers|=AW_DialCompanionOffer(AW_MwscriptCompanionLocal(speaker,&companion),companion);
        n=AW_DialSpecialEntries(offers,person,special);
        for(i=0;i<n;i++)if(special_code[special[i]])list[fixed++]=special_code[special[i]];
        /* the divider is a row of its own (one row's height, the line centred in it) between the entries and the
         * topics, only when both exist */
        {int sep=fixed>0 && !goodbye_only;
         n=AW_DialTopicList(&conv,known,&state,list+fixed+sep,AW_DIAL_MAX_TOPICS-fixed-sep);
         if(AW_DialDividerWanted(fixed,n,goodbye_only))list[fixed]=CODE_SEPARATOR;else sep=0;
         listed=fixed+sep+n;topics_at=fixed+sep;}
    }
    /* DIALOGUE-LINKS-62 (v0.0.62-dev1: a link click worked once, then the links of the new answer stayed dead): the
     * linkable set follows the topic list after EVERY change, in every mode. It was rebuilt only while the window
     * showed the topic list, so with the barter, spell, training or persuasion list showing, a link asked from the
     * text added an answer whose newly learned topics were never made linkable (drawn plain, clicks ignored), and the
     * set kept the topics of an older list. */
    if(linkable){
        if(topics_at>=0)AW_DialLinksSet(linkable,(int)table.topics,list+topics_at,listed-topics_at);
        else{
            static int topics[AW_DIAL_MAX_TOPICS];   /* static: the 68k stack is small */
            int n=goodbye_only?0:AW_DialTopicList(&conv,known,&state,topics,AW_DIAL_MAX_TOPICS);
            AW_DialLinksSet(linkable,(int)table.topics,topics,n);
        }
    }
    for(i=0;i<listed;i++)spent[i]=(unsigned char)(list[i]>=0 && mode==0 && !choice_count?topic_spent(list[i]):0);
    AW_ListBoxReset(&box,listed,label,NULL,shown,list_rows());
    for(i=0;i<box.shown_count;i++)if(list[box.shown[i]]==at){box.selection=i;break;}
}
/* DIALOGUE-RING-DISPOSITION-CHECK-60 (OpenMW DialogueManager::updateOriginalDisposition): the speaker's own disposition
 * changed by a script since the conversation last wrote it (a result's ModDisposition: Fargoth's +50 for his ring):
 * the original and the current one both become it; the permanent change stays */
static void disposition_sync(void){
    int live=AW_MwscriptSpeakerDisposition(speaker_record,speaker_reference,current_base);
    if(live!=current_base)original_base=current_base=live;
}
/* the conversation's derived disposition again, after a change of the speaker's own */
static void dispose(void){
    disposition_sync();
    facts.base=current_base;
    conv.cond.disposition=disposition=AW_DialDisposition(&table,&facts,1);
}
/* the NPC's topic of that name (the Persuasion answers: "Admire Success" ...), -1 none */
static int named_topic(const char *name){
    int k;
    for(k=0;k<conv.topics;k++)if(!Q_strcasecmp(names+NAME_CHARS*k,(char *)name))return conv.topic[k].topic;
    return -1;
}
static void answer_of(int topic,const char *heading);
/* One persuasion (OpenMW DialogueManager::persuade): the rule with a roll, the disposition changes kept for the
 * conversation, Fight and Flee written at once, the bribe's gold paid on success, the answer from "<Kind> Success" or
 * "<Kind> Fail". A bribe the player cannot pay does nothing (OpenMW greys it out). */
static int affordable(int kind){return !bribe_gold[kind] || AW_MwscriptPlayerGold(0)>=bribe_gold[kind];}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the persuasions made (a count) and the last one, for dbg autodialogue's persuasion
 * step (aw_autodial.h AW_DialPersuaded): read only, written by persuade() below; nothing is persuaded through it. A
 * debug observation like asked_count: kept across conversations and New Game (a count, about 40 bytes). */
typedef char persuade_kinds_match[AW_AD_PERSUADE_KINDS==AW_PERSUADE_KINDS?1:-1];
static unsigned long persuaded_count;
static aw_ad_persuasion_t persuaded_last;
/* AUTODIAL-NO-SERVICE-ROW-STEP-76: the rows picked on the Training, Spells and Repair pages (a count) and the last one,
 * for dbg autodialogue's row step (aw_autodial.h AW_DialPicked): its page, label and price, done or why not, the gold,
 * a trained skill's base and the game's hours before and after. Read only, written by train, buy_spell, mend and the
 * page's Back below; nothing is picked through it. A debug observation like persuaded_count: kept across conversations
 * and New Game (a count, about 240 bytes). The fields of the spell's and the piece's verdict (the speaker's trading gold,
 * the spell or piece, its known or condition) are read only while a dbg autodialogue run is on (aw_autodial_frame set),
 * so a pick in play reads nothing more than before; else they stay -1 and "" (never a pass: the verdict calls them not
 * measured). */
static unsigned long picked_count;
static aw_ad_pick_t picked_last;
static aw_ad_pick_t *pick_begin(int page,const char *row_label,int price){
    aw_ad_pick_t *p=&picked_last;
    memset(p,0,sizeof(*p));picked_count++;
    p->page=page;p->price=price;p->skill_before=p->skill_after=-1;
    Q_snprintf(p->label,sizeof(p->label),"%s",row_label?row_label:"");
    p->gold_before=p->gold_after=AW_MwscriptPlayerGold(0);
    p->hours_before=p->hours_after=AW_LedgerGameHours();
    p->pool_before=p->pool_after=-1;p->known_before=p->known_after=p->slot=-1;
    p->condition_before=p->condition_after=p->condition_max=-1;
    if(aw_autodial_frame)p->pool_before=p->pool_after=AW_MwscriptMerchantGold(speaker_record,speaker_reference);
    return p;
}
static void pick_end(aw_ad_pick_t *p,int done,const char *why){
    p->done=done!=0;
    Q_snprintf(p->why,sizeof(p->why),"%s",why?why:"");
    p->gold_after=AW_MwscriptPlayerGold(0);p->hours_after=AW_LedgerGameHours();
    if(aw_autodial_frame)p->pool_after=AW_MwscriptMerchantGold(speaker_record,speaker_reference);
}
/* AUTODIAL-NO-SERVICE-ROW-STEP-76: a Spells page row's spell for the pick (its record id, and whether the player knows
 * it: AFTER 0 before the sale, else after it), and a Repair page row's piece (its record id and the slot of its worn
 * copy, -1 the kind's plain copies, then its condition in whole points with its maximum: AFTER 0 before the mend, else
 * the same copy after it); read only while a run is on */
static void pick_spell(aw_ad_pick_t *p,int spell,int after){
    int has;
    if(!aw_autodial_frame)return;
    has=AW_MwscriptPlayerKnowsSpell(spell);
    if(after){p->known_after=(signed char)has;return;}
    if(!AW_ActorSpellId(spell,p->thing,sizeof(p->thing)))p->thing[0]=0;
    p->known_before=(signed char)has;
}
static void pick_piece(aw_ad_pick_t *p,const aw_dial_ware_t *w,int after){
    int maximum;
    if(!aw_autodial_frame)return;
    if(after){p->condition_after=AW_MwscriptCopyCondition(p->thing,p->slot,&maximum);return;}
    Q_snprintf(p->thing,sizeof(p->thing),"%s",w->id);
    p->slot=(signed char)(w->row>=0 && w->row<AW_INVENTORY_SLOTS?w->row:-1);
    p->condition_before=AW_MwscriptCopyCondition(p->thing,p->slot,&maximum);p->condition_max=maximum;
}
/* a row the player cannot choose now: a bribe of more gold than he has (OpenMW greys those buttons out) */
static int greyed(int r){
    if(r<0 || r>=listed)return 0;
    if(choice_count || list[r]==CODE_SEPARATOR)return 1;   /* DIALOGUE-CHOICES-62: nothing is chosen while a Choice is open; the divider row never */
    if(list[r]<=CODE_TRAIN(0) && list[r]>CODE_TRAIN(3))return AW_MwscriptPlayerGold(0)<train_price[CODE_TRAIN(0)-list[r]];
    if(list[r]<=CODE_SPELL(0) && list[r]>CODE_SPELL(SPELL_ROWS))return AW_MwscriptPlayerGold(0)<sale_price[CODE_SPELL(0)-list[r]];
    if(list[r]<=CODE_WARE(0) && list[r]>CODE_WARE(WARE_ROWS))   /* a repair the player cannot pay greys */
        return mode==6 && AW_MwscriptPlayerGold(0)<ware_price[CODE_WARE(0)-list[r]];
    return list[r]<=CODE_ACTION(0) && list[r]>CODE_ACTION(AW_PERSUADE_KINDS) && !affordable(CODE_ACTION(0)-list[r]);
}
/* DIALOGUE-EXHAUSTED-TOPICS-NOT-SEEN-67: the state a topic row is drawn in, as the list draws it (the colours below:
 * greyed, then specific, then exhausted), for dbg dialrows: a scripted check reads the drawn state, not a colour */
static const char *row_state(int r){
    if(r<0 || r>=listed || list[r]==CODE_SEPARATOR)return "";   /* the divider is a line across its row */
    if(greyed(r))return " (greyed)";
    return spent[r]==TOPIC_SPECIFIC?" (specific)":spent[r]==TOPIC_SPENT?" (exhausted)":"";
}
static void persuade(int kind){
    aw_dial_person_t player,npc;aw_dial_persuasion_t r;int fight,flee;char name[48];aw_ad_persuasion_t *m=&persuaded_last;
    if(!affordable(kind))return;
    m->kind=kind;m->before=disposition;m->gold_before=AW_MwscriptPlayerGold(0);
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    m->their_before=AW_MwscriptSpeakerGold(speaker_record,speaker_reference);   /* its record exists from here */
    AW_DialPersuade(&table,kind,&player,&npc,disposition,AW_Roll(100),fight,flee,&r);
    disposition_sync();
    if(r.temp>0 && r.perm>0 && original_base+r.perm+permanent_change<0)r.perm=-(original_base+permanent_change);
    current_base+=r.temp;permanent_change+=r.perm;
    /* the speaker's own disposition holds the current one (OpenMW persuade: setBaseDisposition), so a later script
     * change is told apart from it (disposition_sync) */
    AW_MwscriptSetSpeakerDisposition(speaker_record,speaker_reference,current_base);
    /* LEVEL-UP-58: every persuasion (bribes too) trains Speechcraft, by its success or failure use value (OpenMW
     * dialoguemanagerimp.cpp persuade: Speechcraft_Success / Speechcraft_Fail) */
    AW_LevelupUse(25,r.success?0:1,1);
    dispose();
    if(r.fight!=fight || r.flee!=flee)AW_MwscriptSetSpeaker(speaker_record,speaker_reference,-1,r.fight,r.flee);
    /* TRANSACTIONS-AS-ORIGINAL-75: a bribe taken goes from the player's gold into the speaker's own (OpenMW 0.53
     * mwdialogue/dialoguemanagerimp.cpp persuade 549-563) */
    if(r.success && bribe_gold[kind]){
        if(aw_tx_item){   /* DBG-GOLD-TRANSACTION-LOG-75; the speaker's gold -1 when it is not known */
            if(m->their_before>=0)
                AW_TxCause("bribe of %d gold to %s (reference %lu); the speaker's gold carried %ld -> %ld",bribe_gold[kind],
                             speaker_record,speaker_reference,m->their_before,m->their_before+bribe_gold[kind]);
            else AW_TxCause("bribe of %d gold to %s (reference %lu)",bribe_gold[kind],speaker_record,speaker_reference);
        }
        AW_MwscriptPlayerGold(-bribe_gold[kind]);
        AW_TX_CAUSE_END();
        if(!AW_MwscriptGiveSpeakerGold(speaker_record,speaker_reference,bribe_gold[kind]))
            Con_Printf("Dialogue: no room to keep the bribe with the speaker.\n");
    }
    Q_snprintf(name,sizeof(name),"%s %s",answer_topic[kind],r.success?"success":"fail");
    answer_of(named_topic(name),T(AW_DIAL_TEXT_ADMIRE+kind,actions[kind]));
    /* Fight from disposition (DIALOGUE-FIGHT-DISPOSITION-57): a taunt or a failed intimidation can bring the Fight
     * rating to 100; the speaker attacks and the conversation ends (OpenMW: the actor turns hostile) */
    if(AW_MwscriptSpeakerAggro(speaker,disposition)>0)fight_started=1;
    m->success=r.success;m->after=disposition;m->hostile=fight_started;
    m->gold_after=AW_MwscriptPlayerGold(0);m->their_after=AW_MwscriptSpeakerGold(speaker_record,speaker_reference);
    persuaded_count++;
}
/* Goodbye (OpenMW DialogueManager::goodbyeSelected): the speaker's own disposition becomes what it was plus the
 * permanent change, clamped so the derived disposition stays within 0..100; the derived disposition at an own
 * disposition of 0 is counted without a Charm on the speaker (goodbyeSelected subtracts its magnitude: a Charm is
 * never made the speaker's own; DIALOGUE-DISPOSITION-CHARM-ZERO-67) */
static void goodbye(void){
    int zero,v;float charm;
    if(!permanent_change && original_base==current_base)return;
    disposition_sync();             /* OpenMW goodbyeSelected: updateOriginalDisposition first */
    charm=facts.charm;facts.base=0;facts.charm=0;zero=AW_DialDisposition(&table,&facts,0);facts.charm=charm;
    v=original_base+permanent_change;
    if(v<-zero)v=-zero;
    if(v>100-zero)v=100-zero;
    AW_MwscriptSetSpeakerDisposition(speaker_record,speaker_reference,v);   /* (a negative v too: no -1 sentinel) */
}

static void release(void){
    if(file){fclose(file);file=NULL;}
    free(buffer);buffer=NULL;free(names);names=NULL;free(history);history=NULL;free(paras);paras=NULL;free(ui_texts);ui_texts=NULL;
    free(wares);wares=NULL;free(ware_label);ware_label=NULL;ware_count=0;
    free(sm);sm=NULL;free(sm_known);sm_known=NULL;free(sm_label);sm_label=NULL;sm_known_count=0;
    free(en);en=NULL;free(en_wares);en_wares=NULL;free(en_label);en_label=NULL;en_items=0;en_item=en_gem=en_edit=-1;
    free(ew);ew=NULL;free(ew_view);ew_view=NULL;free(ew_pics);ew_pics=NULL;   /* ENCHANT-WINDOW-73 */
    bw_free();                                                                  /* BARTER-UI-ICONS-62 */
    memset(&conv,0,sizeof(conv));active=0;speaker=NULL;listed=0;history_len=0;nparas=0;nhits=0;focus=-1;
    choice_count=0;choice_focus=-1;hint_until=0;self_enchant=0;
}
static void closed(void){
    edict_t *e=speaker;int travel=travel_after,dispo=disposition,fighting=fight_started,share=share_after;
    unsigned long share_ref=speaker_reference;
    if(active)goodbye();
    release();
    if(travel && e)AW_SceneTravelWith(e);      /* the menu opens once the window has gone (aw_scene.c AW_SceneTick) */
    /* DIALOGUE-COMPANION-SHARE-MISSING-68: the share opens once the window has gone (aw_cstrip.c, the next frame) */
    if(share && e && !e->free && share_ref)AW_CStripShareLater((unsigned)share_ref,pr_strings+e->v.netname);
    share_after=0;
    /* DIALOGUE-AGGRO-62: an answer's SetFight takes effect when the talk ends (OpenMW 0.51 actors.cpp: the actor whose
     * Fight with the disposition and distance biases reaches 100 engages the player it sees; a robber's "SetFight 100 /
     * Goodbye" with no StartCombat); StartCombat in an answer starts the fight at once (aw_mwhost.c actor_of) */
    if(e && !e->free && !fighting && !travel)AW_MwscriptSpeakerAggro(e,dispo);
}

/* A console character in COLOR: drawn as usual, then the pixels it changed take the colour (any console font). */
static void char_in(int x,int y,int c,int color){
    byte keep[16*16];int w=char_w(),h=char_h(),i,j;
    if(w>16 || h>16 || x<0 || y<0 || x+w>(int)vid.conwidth || y+h>(int)vid.conheight){AW_ConsoleCharacter(x,y,c);return;}
    for(j=0;j<h;j++)memcpy(keep+16*j,vid.conbuffer+(y+j)*vid.conrowbytes+x,(size_t)w);
    AW_ConsoleCharacter(x,y,c);
    for(j=0;j<h;j++)for(i=0;i<w;i++){
        byte *p=vid.conbuffer+(y+j)*vid.conrowbytes+x+i;
        if(*p!=keep[16*j+i])*p=(byte)color;
    }
}
/* the link (span index) holding character AT of paragraph P, -1 none */
static int span_at(const para_t *p,int at){
    int k;
    for(k=0;k<p->spans;k++)
        if(at>=p->span[k].offset && at<p->span[k].offset+p->span[k].length)return link_on(p->span[k].topic)?k:-1;
    return -1;
}
/* DIALOGUE-HOVER-COLOURS-MISSING-73: the original's hover and pressed colours (Morrowind.ini [FontColor]: each text kind
 * has a colour, an _over colour under the pointer and a _pressed colour while the button is held; OpenMW 0.51
 * dialogue.cpp createHotStyle link/linkOver/linkPressed). What the pointer is on is found by hover_find (before draw)
 * with the SAME tests, in the same order, as a click (key / choice_key K_MOUSE1), so the row that lights up is the row
 * a click picks. */
#define HOVER_NONE 0
#define HOVER_LINK 1                /* a link of the text: every run of that link (paragraph, span) lights up */
#define HOVER_CHOICE 2              /* a Choice row */
#define HOVER_LIST 3                /* a row of the topic list (its index in the shown rows) */
#define HOVER_GOODBYE 4             /* the Goodbye button, while no Choice waits: its whole row lights up */
static int hover_kind,hover_index,hover_para=-1,hover_span=-1,hover_pressed,hover_link_col,hover_normal_col;
/* The game palette may hold no entry near an _over or _pressed colour: measured off the stills (r4-g17310), the link
 * blue 112,126,207, its _over 143,155,218 and the blue topic row all fall on the same entry (drawn 144,170,206), so the
 * hover was reported and not seen. The colour is stepped toward white until it is a different entry from the one
 * under it (normal -> over -> pressed), so every state shows. */
static int lit(int below,int r,int g,int b){
    int t,c=AW_UIColor(r,g,b);
    for(t=1;c==below && t<=4;t++)c=AW_UIColor(r+(255-r)*t/4,g+(255-g)*t/4,b+(255-b)*t/4);
    return c;
}
/* once a frame (hover_find): LINK = color_link_over 143,155,218 / _pressed 175,184,228 (links, Choice rows and the
 * blue topic rows); else the gold rows: unlit AW_DIAL_GOLD_UNLIT (OpenMW's color_normal 202,165,96), under the pointer
 * AW_DIAL_GOLD_OVER, held AW_DIAL_GOLD_PRESSED (aw_dial_links.h). DIALOGUE-HOVER-COLOURS-MISSING-73 (the maintainer's
 * pick, 2026-12-13): the unlit rows were drawn in the console letters' own light colour, so the over colour
 * 223,201,159 came out DARKER and pinker than the row it lit; now the unlit row is the darker gold and the highlight a
 * lighter gold above it, all three in the same gold hue. The pane frame stays one colour in every state.
 * THE DRAWN COLOUR, NOT THE ASKED ONE: the game palette holds no entry near the unlit or the held gold, so a pick
 * (AW_UIColor) drew the unlit rows in a status-bar salmon 214,154,123 and the held row in the hover cream (v0.0.73-dev11,
 * measured off its stills). The three states are drawn in the UI's window inks (aw_ui.c AW_UIInk) and the screen is
 * shown through the game palette with the golds written into them (dialogue_palette below), so what reaches the screen
 * is the gold itself; tests/aga_ui_test.c checks the colour each state shows after that mapping. */
static const unsigned long dial_golds[AW_DIAL_INKS]={AW_DIAL_GOLD_UNLIT,AW_DIAL_GOLD_OVER,AW_DIAL_GOLD_PRESSED};
int AW_UIInk(int k);                                         /* aw_ui.c, the window inks */
byte *AW_UIInkPalette(const unsigned long *rgb,int n);
extern byte *(*aw_dialogue_palette)(void);
/* the dialogue screen's palette (aw_ui.c AW_UIMenuPalette, view.c V_UpdatePalette): the game's with the three golds in
 * the window inks while a conversation shows; NULL otherwise and while the Enchanting window fills the screen (its item
 * and effect icons use those entries) */
static byte *dialogue_palette(void){
    if(!active || ew_on() || bw_on())return NULL;   /* the Barter window's item pictures too (BARTER-UI-ICONS-62) */
    return AW_UIInkPalette(dial_golds,AW_DIAL_INKS);
}
static void hover_colours(void){
    int link=lit(AW_UIColor(112,126,207),143,155,218);
    hover_link_col=hover_pressed?lit(link,175,184,228):link;
    hover_normal_col=AW_UIInk(hover_pressed?AW_DIAL_INK_PRESSED:AW_DIAL_INK_OVER);
}
static int hover_colour(int link){return link?hover_link_col:hover_normal_col;}
/* DBG-SCREEN-REPORT-73: while a screen report is made (AW_DialScreen), where the window's texts go */
static const aw_screen_sink_t *report_sink;
/* one console-letter text of the window as text() and the conversation's lines draw it: the characters that fit left of
 * RIGHT, its rectangle the letters' cells */
static void report_text(const char *kind,int x,int y,const char *s,int right){
    char fits[AW_SCREEN_TEXT];int n=0,cw=char_w(),r[4];
    if(!report_sink)return;
    for(;s && s[n] && n<(int)sizeof(fits)-1 && x+(n+1)*cw<=right;n++)fits[n]=s[n];
    fits[n]=0;
    if(!n)return;
    r[0]=x;r[1]=y;r[2]=n*cw;r[3]=char_h();
    report_sink->text(report_sink->report,"dialogue",kind,r,fits);
}
/* the lines of the conversation that fit, newest at the bottom (SCROLL lines up): one pass over the wrapped lines,
 * counting them (DRAW 0) or drawing those from line FIRST on, the links in link blue (the focused one on a band) and
 * each visible run of a link recorded in hits[] for the mouse and Tab; DRAW 2 (DBG-SCREEN-REPORT-73): the lines a
 * DRAW 1 pass drew, given to the screen report instead (nothing drawn, hits[] kept) */
static int history_lines(int draw,int first){
    int cols=text_cols(),rows=text_rows(),line=0,y=text_y(),i,j,k,x0,blue=AW_UIColor(112,126,207);
    char text_[1100],out[64];const char *q;
    if(cols>(int)sizeof(out)-2)cols=(int)sizeof(out)-2;
    if(draw==1)nhits=0;
    for(i=0;i<nparas;i++){
        const para_t *p=&paras[i];int n=p->len<(int)sizeof(text_)-1?p->len:(int)sizeof(text_)-1,indent=p->heading==1;
        /* a message box: the game's notify colour (Morrowind.ini FontColor color_notify 223,201,159) */
        int notify=p->heading==PARA_MESSAGE?AW_UIColor(223,201,159):-1;
        memcpy(text_,history+p->start,(size_t)n);text_[n]=0;
        for(q=text_;;line++){
            int base=(int)(q-text_),len;
            if(!AW_DialWrapNext(&q,cols-indent*2,out,sizeof(out)))break;
            if(!draw || line<first || line>=first+rows)continue;
            x0=BOX_X+PAD+indent*char_w();
            if(draw==2){report_text(p->heading==1?"heading":p->heading==PARA_MESSAGE?"message":"line",x0,y,out,list_x()-6);
                        y+=row_h();continue;}
            if(p->heading==1)AW_UIFill(BOX_X+PAD,y-1,cols*char_w(),row_h(),AW_UIColor(62,53,36));
            len=(int)strlen(out);
            for(j=0;j<len;j++){
                int x=x0+j*char_w();
                if(x+char_w()>list_x()-6)break;
                k=span_at(p,base+j);
                if(k<0){
                    if(notify>=0)char_in(x,y,(unsigned char)out[j],notify);
                    else AW_ConsoleCharacter(x,y,(unsigned char)out[j]);
                    continue;
                }
                /* a new run of this link on this line: a hit */
                if((j==0 || span_at(p,base+j-1)!=k) && nhits<HITS){
                    hit_t *h=&hits[nhits++];int e=j;
                    while(e<len && span_at(p,base+e)==k)e++;
                    h->x=(short)x;h->y=(short)y;h->w=(short)((e-j)*char_w());h->topic=p->span[k].topic;
                    h->para=(short)i;h->span=(short)k;
                    if(focus==nhits-1)AW_UIFill(x,y-1,h->w,row_h(),AW_UIColor(46,46,92));
                }
                char_in(x,y,(unsigned char)out[j],hover_kind==HOVER_LINK && hover_para==i && hover_span==k?hover_colour(1):blue);
            }
            y+=row_h();
        }
    }
    /* DIALOGUE-CHOICES-62: the open Choice's rows under the last answer, one option a row (wrapped, indented), in
     * link blue, the keyboard's row on a band; each visible line of a row is a hit (para AW_DIAL_HIT_CHOICE, span =
     * the row) for the mouse */
    for(i=0;i<choice_count;i++){
        const char *rest=choice_text[i];
        for(;;line++){
            if(!AW_DialWrapNext(&rest,cols-2,out,sizeof(out)))break;
            if(!draw || line<first || line>=first+rows)continue;
            x0=BOX_X+PAD+char_w();
            if(draw==2){report_text("choice",x0,y,out,list_x()-6);y+=row_h();continue;}
            if(nhits<HITS){
                hit_t *h=&hits[nhits++];
                h->x=(short)x0;h->y=(short)y;h->w=(short)((int)strlen(out)*char_w());h->topic=0;
                h->para=(short)AW_DIAL_HIT_CHOICE;h->span=(short)i;
            }
            if(i==choice_focus)AW_UIFill(BOX_X+PAD,y-1,cols*char_w(),row_h(),AW_UIColor(46,46,92));
            for(j=0;out[j];j++){
                int x=x0+j*char_w();
                if(x+char_w()>list_x()-6)break;
                char_in(x,y,(unsigned char)out[j],hover_kind==HOVER_CHOICE && hover_index==i?hover_colour(1):blue);
            }
            y+=row_h();
        }
    }
    return line;
}
/* DIALOGUE-SCROLLBARS-62: the two panes' thin bars (aw_dial_links.c AW_DialBar): the text's beside the column rule,
 * the list's at the list's right edge; drawn from the scroll state each frame, so the wheel, the keys and a drag stay
 * in step */
#define BAR_TEXT 0
#define BAR_LIST 1
static int bar_drag=-1;              /* the bar a mouse press started on (held: a drag moves it), -1 none */
static int bar_x(int which){return which==BAR_TEXT?list_x()-5:list_x()+LIST_W-AW_DIAL_BAR_W;}
static int sbar_y(int which){return which==BAR_TEXT?text_y()-2:list_y()-1;}
static int bar_h(int which){return which==BAR_TEXT?BOX_Y+BOX_H-PAD-text_y()+2:list_rows()*row_h();}
static int rgb(unsigned c){return AW_UIColor((int)(c>>16)&255,(int)(c>>8)&255,(int)c&255);}
/* the pane's lines: total, visible and the first shown */
static void bar_lines(int which,int *total,int *visible,int *first){
    if(which==BAR_TEXT){*total=history_lines(0,0);*visible=text_rows();*first=*total-*visible-scroll;if(*first<0)*first=0;}
    else{*total=box.shown_count;*visible=list_rows();*first=box.top;}
}
static void draw_bar(int which){
    int total,visible,first,pos,len,x=bar_x(which),y=sbar_y(which),h=bar_h(which);
    int a=AW_DIAL_BAR_ARROW;
    bar_lines(which,&total,&visible,&first);
    if(!AW_DialBar(total,visible,first,h-2*a,&pos,&len)){AW_UIFill(x,y,AW_DIAL_BAR_W,h,rgb(AW_DIAL_BAR_DIM));return;}
    AW_UIFill(x,y,AW_DIAL_BAR_W,h,rgb(AW_DIAL_BAR_TRACK));
    /* the arrow ends: a point (one pixel) over a base (the bar's width), up at the top, down at the bottom */
    AW_UIFill(x+1,y,1,1,rgb(AW_DIAL_BAR_THUMB));AW_UIFill(x,y+1,AW_DIAL_BAR_W,1,rgb(AW_DIAL_BAR_THUMB));
    AW_UIFill(x,y+h-2,AW_DIAL_BAR_W,1,rgb(AW_DIAL_BAR_THUMB));AW_UIFill(x+1,y+h-1,1,1,rgb(AW_DIAL_BAR_THUMB));
    AW_UIFill(x,y+a+pos,AW_DIAL_BAR_W,len,rgb(AW_DIAL_BAR_THUMB));
}
/* the pane's first line set to FIRST */
static void bar_set(int which,int total,int visible,int first){
    if(which==BAR_TEXT){scroll=total-visible-first;if(scroll<0)scroll=0;}
    else AW_ListBoxScroll(&box,first);
}
/* the pane scrolled so the thumb's centre sits at mouse Y (a drag) */
static void bar_move(int which,int mouse_y){
    int total,visible,first;
    bar_lines(which,&total,&visible,&first);
    bar_set(which,total,visible,
            AW_DialBarFirst(total,visible,bar_h(which)-2*AW_DIAL_BAR_ARROW,mouse_y-sbar_y(which)-AW_DIAL_BAR_ARROW));
}
/* a plain click on the bar: arrow ends a line, the track a page, the thumb grabbed (dragged while held) */
static void bar_click(int which,int mouse_y){
    int total,visible,first,grab;
    bar_lines(which,&total,&visible,&first);
    bar_set(which,total,visible,AW_DialBarClick(total,visible,first,bar_h(which),mouse_y-sbar_y(which),&grab));
    bar_drag=grab?which:-1;
}
static int bar_at(int mouse_x,int mouse_y){
    int which;
    for(which=BAR_TEXT;which<=BAR_LIST;which++)
        if(mouse_x>=bar_x(which)-1 && mouse_x<bar_x(which)+AW_DIAL_BAR_W+1 && mouse_y>=sbar_y(which) &&
           mouse_y<sbar_y(which)+bar_h(which))return which;
    return -1;
}
static void bar_dragged(int mouse_x,int mouse_y){
    if(active && ew_on()){ew_dragged(mouse_x,mouse_y);return;}   /* ENCHANT-WINDOW-73: the window's bars */
    if(bw_on()){bw_dragged(mouse_x,mouse_y);return;}              /* BARTER-UI-ICONS-62: the grids' scroll bars */
    if(active && bar_drag>=0)bar_move(bar_drag,mouse_y);
}
static void draw_history(void){
    int rows=text_rows(),total=history_lines(0,0),first;
    if(scroll>total-rows)scroll=total-rows;
    if(scroll<0)scroll=0;
    first=total-rows-scroll;
    history_lines(1,first<0?0:first);
}
/* DIALOGUE-HOVER-COLOURS-MISSING-73: what the pointer is on, as a click would find it: a Choice open = a bar, Goodbye,
 * else a Choice row (choice_key); otherwise Goodbye, a bar, a link of the text (the hits the last frame drew: the array
 * a click reads), a row of the topic list (key). A bar, a link that asks nothing, the divider row and a Goodbye that
 * waits for a Choice: none. */
extern qboolean keydown[256];
int AW_WorldUIActive(void);
void AW_WorldUIPointer(int *x,int *y);
static int on_goodbye(int mouse_x,int mouse_y);
static void hover_find(void){
    int mx=-1,my=-1,hit,lineno,lr;
    hover_kind=HOVER_NONE;hover_index=hover_para=hover_span=-1;hover_pressed=keydown[K_MOUSE1]!=0;
    if(!active || !AW_WorldUIActive())return;
    hover_colours();
    AW_WorldUIPointer(&mx,&my);
    if(on_goodbye(mx,my)){if(!choice_count)hover_kind=HOVER_GOODBYE;return;}
    if(bar_at(mx,my)>=0)return;
    if(choice_count){
        if((hit=AW_DialChoiceAt(hits,nhits,mx,my,row_h()))>=0){hover_kind=HOVER_CHOICE;hover_index=hit;}
        return;
    }
    if((hit=AW_DialLinkHit(hits,nhits,mx,my,row_h()))>=0){
        if(hits[hit].para>=0 && !goodbye_only && link_on(hits[hit].topic)){
            hover_kind=HOVER_LINK;hover_index=hit;hover_para=hits[hit].para;hover_span=hits[hit].span;}
        return;
    }
    if(mx>=list_x() && mx<list_x()+LIST_W && my>=list_y()-1 && my<list_y()-1+list_rows()*row_h()){
        lineno=(my-(list_y()-1))/row_h();
        if(box.top+lineno>=box.shown_count)return;
        lr=box.shown?box.shown[box.top+lineno]:box.top+lineno;
        if(lr<listed && list[lr]==CODE_SEPARATOR)return;
        hover_kind=HOVER_LIST;hover_index=box.top+lineno;
    }
}
static void draw(void){
    char line[64];int i,y,rows=list_rows(),right=BOX_X+BOX_W-PAD,dark=AW_UIColor(29,23,17),pick=AW_UIColor(62,53,36);
    const char *who=speaker?pr_strings+speaker->v.netname:"";
    if(ew_on()){ew_draw();return;}   /* ENCHANT-WINDOW-73: the Enchanting window fills the screen */
    if(bw_on()){bw_draw();return;}   /* BARTER-UI-ICONS-62: so does the Barter window */
    hover_find();
    AW_ListBoxSetVisible(&box,rows);
    AW_UIBox(BOX_X,BOX_Y,BOX_W,BOX_H);
    /* DIALOGUE-WINDOW-LAYOUT-57: the speaker's name is the window's header, as the title of the inventory, map and
     * magic windows: the original title bar (aw_icons.c) with the name in the game's own font in its plaque, drawn as
     * they draw it (the small font around it, the plain centred name where the art is missing); the body text and the
     * right column stay in the console font. The bar is 12 rows high and ends above the disposition bar's row. */
    AW_UISmallBegin();
    if(!aw_title_bar || !aw_title_bar(BOX_X+4,BOX_Y+4,BOX_W-8,who))
        AW_UITextCentred(BOX_X+4,BOX_Y+4,BOX_W-8,12,who,AW_UIColor(223,199,144));
    AW_UISmallEnd();
    /* the thin line along the title bar's bottom edge, where the inventory's pane frames start under its bar: the house
     * thin line (AW_UIThinBox's muted gold, AW_UI_THIN_LINE), in the row just under the 12-row bar */
    AW_UIFill(BOX_X+4,BOX_Y+4+12,BOX_W-8,AW_UI_THIN_LINE,AW_UIColor(120,109,87));
    if(person){   /* the disposition bar, the right column's top row (DIALOGUE-WINDOW-LAYOUT-57; OpenMW 0.51
                   * DialogueWindow::updateDisposition: a person only, "N/100" on it): 0..100, blue */
        int d=disposition<0?0:disposition>100?100:disposition,fill=LIST_W*d/100;
        Q_snprintf(line,sizeof(line),"%d/100",disposition);
        AW_UIFill(list_x(),bar_y()-1,LIST_W,char_h()+2,dark);
        if(fill>0)AW_UIFill(list_x(),bar_y()-1,fill,char_h()+2,AW_UIColor(38,56,170));
        text(list_x()+(LIST_W-(int)strlen(line)*char_w())/2,bar_y(),line,right);
    }
    (void)pick;draw_bar(BAR_TEXT);   /* the text's thin bar stands where the column rule was (DIALOGUE-SCROLLBARS-62) */
    draw_history();
    AW_UIFill(list_x(),body_y()-2,LIST_W,char_h()+4,dark);
    Q_snprintf(line,sizeof(line),"Find: %s_",box.search);
    text(list_x()+2,body_y(),line,right);
    {   /* DIALOGUE-ARROWS-MOVE-POINTER-60: the pane the keys work in, framed (Tab switches it) */
        int x0=pane==PANE_TEXT?BOX_X+PAD-1:list_x()-2,x1=pane==PANE_TEXT?list_x()-6:list_x()+LIST_W+1;
        int y0=(pane==PANE_TEXT?text_y():body_y())-3,y1=BOX_Y+BOX_H-PAD+1,c=AW_UIColor(150,126,80);
        AW_UIFill(x0,y0,x1-x0+1,1,c);AW_UIFill(x0,y1,x1-x0+1,1,c);AW_UIFill(x0,y0,1,y1-y0+1,c);AW_UIFill(x1,y0,1,y1-y0+1,c);
    }
    for(i=0;i<rows && box.top+i<box.shown_count;i++){
        y=list_y()+i*row_h();
        /* the highlighted row: bright while the list has the keys, dim while the text has them */
        if(box.shown[box.top+i]<listed && list[box.shown[box.top+i]]==CODE_SEPARATOR){
            /* DIALOGUE-WINDOW-LAYOUT-57: the divider row (OpenMW 0.51 updateTopicsPane addSeparator): no highlight, the
             * line across the middle of its row */
            AW_UIFill(list_x()+2,y+char_h()/2,LIST_W-AW_DIAL_BAR_W-4,1,AW_UIColor(150,126,80));
            continue;
        }
        if(box.top+i==box.selection)AW_UIFill(list_x(),y-1,LIST_W,row_h(),pane==PANE_LIST?pick:AW_UIColor(44,38,28));
        if(hover_kind==HOVER_LIST && hover_index==box.top+i){   /* DIALOGUE-HOVER-COLOURS-MISSING-73: under the pointer */
            int lr=box.shown[box.top+i],x=list_x()+2,c;const char *s=label(NULL,lr);
            c=hover_colour(lr<listed && spent[lr]==TOPIC_SPECIFIC && !greyed(lr));
            for(;*s && x+char_w()<=right;s++,x+=char_w())char_in(x,y,(unsigned char)*s,c);
        }else if(greyed(box.shown[box.top+i]) || (box.shown[box.top+i]<listed && spent[box.shown[box.top+i]])){
            /* OpenMW's colours: specific 0.45 0.5 0.8, exhausted 0.3 0.3 0.3; a greyed-out row as before */
            int kind=box.shown[box.top+i]<listed?spent[box.shown[box.top+i]]:0;
            const char *s=label(NULL,box.shown[box.top+i]);int x=list_x()+2,
                g=kind==TOPIC_SPECIFIC?AW_UIColor(115,128,204):kind==TOPIC_SPENT?AW_UIColor(77,77,77):AW_UIColor(96,90,80);
            if(greyed(box.shown[box.top+i]))g=AW_UIColor(96,90,80);
            for(;*s && x+char_w()<=right;s++,x+=char_w())char_in(x,y,(unsigned char)*s,g);
        }else{   /* an unlit topic row: the darker gold (DIALOGUE-HOVER-COLOURS-MISSING-73), below its highlight */
            const char *s=label(NULL,box.shown[box.top+i]);int x=list_x()+2,g=AW_UIInk(AW_DIAL_INK_UNLIT);
            for(;*s && x+char_w()<=right;s++,x+=char_w())char_in(x,y,(unsigned char)*s,g);
        }
    }
    if(!box.shown_count)text(list_x()+2,list_y(),"(no topics)",right);
    draw_bar(BAR_LIST);
    AW_UIFill(list_x(),button_y()-1,LIST_W,row_h(),hover_kind==HOVER_GOODBYE?AW_UIColor(104,86,50):dark);
    {const char *g=T(AW_DIAL_TEXT_GOODBYE,"Goodbye");int glyphs=(int)strlen(g),x;
     if(glyphs>LIST_W/char_w())glyphs=LIST_W/char_w();
     x=list_x()+(LIST_W-glyphs*char_w())/2;
     /* DIALOGUE-GOODBYE-BLOCKED-HINT-67: greyed out with the topics while a Choice waits */
     if(choice_count)for(;*g && x+char_w()<=right;g++,x+=char_w())char_in(x,button_y(),(unsigned char)*g,AW_UIColor(96,90,80));
     else if(hover_kind==HOVER_GOODBYE)for(;*g && x+char_w()<=right;g++,x+=char_w())char_in(x,button_y(),(unsigned char)*g,hover_colour(0));
     else text(x,button_y(),g,right);}
    if(choice_count && hint_until>realtime)AW_UIHintBox(BOX_X,BOX_Y,BOX_W,BOX_H,CONTINUE_FIRST,2);
}
/* %PCRank, %NextPCRank and %Cell of this conversation (aw_dial.c AW_DialFillDefines) */
#define CELL_CHARS 64
/* PC (and NEXT, AW_DIAL_FACTION_ID bytes each): the player's rank and the next in the speaker's faction, "%" without
 * one; CELL (CELL_CHARS): the player's cell */
static void rank_values(char *pc,char *next,char *cell){
    const char *slash;int rank=-1,expelled=0;
    strcpy(pc,"%");strcpy(next,"%");
    if(facts.faction && facts.rank){
        rank=facts.rank(facts.faction,&expelled);
        read_string(AW_DialRankAt(&table,facts.faction,rank<0?0:rank),pc,AW_DIAL_FACTION_ID);
        read_string(AW_DialRankAt(&table,facts.faction,rank+1>AW_DIAL_RANKS-1?AW_DIAL_RANKS-1:rank+1),next,
                    AW_DIAL_FACTION_ID);
    }
    /* the player's cell: the place name the HUD shows (the map's message, "AmiWind / Seyda Neen") */
    slash=strrchr(cl.levelname,'/');
    strncpy(cell,slash?slash+1+(slash[1]==' '):cl.levelname,CELL_CHARS-1);cell[CELL_CHARS-1]=0;
}
static void rank_defines(const char *in,char *out,int capacity){
    char pc[AW_DIAL_FACTION_ID],next[AW_DIAL_FACTION_ID],cell[CELL_CHARS];
    rank_values(pc,next,cell);
    AW_DialFillDefines(in,out,capacity,pc,next,cell);
}
/* A line of this conversation with every define filled in one pass through the getter table (aw_textdef.c,
 * TEXT-MACROS-DIALOGUE-CODES-59: the builder's codes, no name search; the link marks kept): the player's values, the
 * speaker's, the conversation's ranks and the player's cell. 0 when that is off (aw_text_lut 0): the previous chain. */
static int fill_line(const char *in,char *out,int capacity){
    aw_textdef_values_t v;char pc[AW_DIAL_FACTION_ID],next[AW_DIAL_FACTION_ID],cell[CELL_CHARS];
    if(!speaker || !AW_GlutDefineValues(speaker,row,&v))return 0;
    rank_values(pc,next,cell);
    v.pc_rank=pc;v.pc_next_rank=next;v.cell=cell;
    AW_TextDefines(out,capacity,in,&v);
    return 1;
}
/* Ask TOPIC (a row of the list or a link): its name as a heading, the answer under it with its links (the spans kept
 * through the define filling), the topics it names made known. A link to a topic this NPC does not answer: nothing. */
static void result_choice(const char **texts,int ntexts,const aw_mwcell_t *numbers,int count){
    int i;
    if(!texts){goodbye_only=1;choice_count=0;return;}
    for(i=0;i<ntexts && i<count && choice_count<CHOICES;i++){
        Q_snprintf(choice_text[choice_count],sizeof(choice_text[0]),"%s",texts[i]);choice_number[choice_count++]=numbers[i].i;}
    choice_focus=-1;scroll=0;            /* the rows in view under the answer; no row chosen for Enter yet */
}
/* ClearInfoActor (OpenMW clearInfoActor: the last entry this speaker added to the topic's journal page goes) */
static void result_clear(void){
    if(choice_topic>=0)AW_DialHeardRemoveLast(choice_topic,speaker?pr_strings+speaker->v.netname:"");
}
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the answer whose result script runs now (aw_dial.h AW_DialResultOrigin) */
static int result_topic=-1;static long result_entry=-1;
int AW_DialResultOrigin(char *topic,int size,long *entry){
    int length;long at;
    if(result_entry<0 || !topic || size<1)return 0;
    topic[0]=0;
    if(result_topic>=0 && (at=AW_DialTopicName(&table,result_topic,&length))>=0){
        if(length>size-1)length=size-1;
        if(read_file(NULL,at,topic,length))topic[length]=0;else topic[0]=0;
    }
    if(entry)*entry=result_entry;
    return 1;
}
/* DBG-GOLD-TRANSACTION-LOG-75: a result script's deal closed (AW_TX_DEAL_OPEN before the run) with the speaker, the
 * topic and the answer's entry: what its AddItem and RemoveItem lines moved, summed up */
static void result_deal_close(void){
    char topic[64];long entry=-1;
    if(!aw_tx_item)return;
    if(!AW_DialResultOrigin(topic,(int)sizeof(topic),&entry))topic[0]=0;
    AW_TxDealClose("dialogue result: %s (reference %lu), topic \"%s\", entry %ld",speaker_record,speaker_reference,topic,
                   entry);
}
static void result_from(int answer,int topic){
    result_topic=topic;result_entry=answer>=0 && answer<conv.answers?(long)conv.answer[answer].entry:-1;
}
/* the answer's result script, run once it is shown (OpenMW DialogueManager::executeScript after the text) */
static void run_result(int answer,int topic){
    static char script[RESULT_TEXT];long at=AW_DialScriptAt(&conv,answer);int n;   /* static: the 68k stack is small */
    if(at<0)return;
    read_string(at,script,sizeof(script));
    if((n=(int)strlen(script))<=0)return;
    choice_count=0;choice_topic=topic;
    aw_dial_result_choice=result_choice;aw_dial_result_clear=result_clear;
    result_from(answer,topic);
    AW_TX_DEAL_OPEN();   /* DBG-GOLD-TRANSACTION-LOG-75: a quest reward, a hand-over, a gift, a fine: one sum */
    AW_MwscriptRunResult(speaker_record,speaker_reference,script,n);
    result_deal_close();
    result_from(-1,-1);
    aw_dial_result_choice=NULL;aw_dial_result_clear=NULL;
    dispose();                       /* a result may change the disposition (ModDisposition, SetDisposition) */
}
/* this speaker has an answer to TOPIC now (the test of AW_DialTopicList, without the known check) */
static int answers_topic(int topic){
    int refused=0;
    if(AW_DialTopicKind(&table,topic)!=AW_DIAL_KIND_TOPIC || AW_DialFind(&conv,topic)<0)return 0;
    return AW_DialPick(&conv,topic,&state,&refused)>=0 || refused;
}
/* an answer's text into the conversation with its links (the spans kept through the define filling), the topics it
 * names made known */
static void show_answer(int answer){
    int i,n,found;static char raw[1024],marked[1100],ranked[1100],filled[1100],plain[1100];   /* static: small stack */
    aw_dial_span_t spans[PARA_SPANS],kept[PARA_SPANS];
    read_string(AW_DialTextAt(&conv,answer),raw,sizeof(raw));
    n=AW_DialSpans(&conv,answer,read_file,NULL,spans,PARA_SPANS);
    AW_DialMarkSpans(raw,spans,n,marked,sizeof(marked));
    if(!fill_line(marked,filled,sizeof(filled))){        /* aw_text_lut 0: the previous chain of three scans */
        rank_defines(marked,ranked,sizeof(ranked));
        AW_GlutFill(speaker,row,ranked,filled,sizeof(filled));
    }
    AW_DialTakeSpans(filled,spans,n,plain,sizeof(plain),kept,&found);
    append_spans(plain,0,kept,found);
    /* DIALOGUE-LINKS-62: a topic the text names is learned only when this speaker answers it (OpenMW
     * DialogueManager::parseText adds a keyword to the known topics only for the actor's own topics) */
    for(i=0;i<n;i++)if(answers_topic(spans[i].topic))know(spans[i].topic);
}
/* The greeting (OpenMW DialogueManager::startDialogue): the first Greeting topic's answer this speaker passes now,
 * shown, its topics made known and its result script run. 0 when the table has none for this speaker (then the
 * voice table's line is shown, as before). */
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the greeting this open picked (its topic, its INFO entry; -1 none), for dbg events */
static int greeted_topic=-1;static long greeted_entry=-1;
static int greet(void){
    int topic,answer;
    conv.cond.choice=-1;
    if((answer=AW_DialGreeting(&conv,&state,&topic))<0)return 0;
    greeted_topic=topic;greeted_entry=answer<conv.answers?(long)conv.answer[answer].entry:-1L;
    show_answer(answer);
    {   /* the spoken greeting follows the picked one (VOICE-COVERAGE-58): that INFO's voice from the voice table */
        static char raw[1024];
        read_string(AW_DialTextAt(&conv,answer),raw,sizeof(raw));
        {   /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (developer 1): the greeting picked, as answer_of's line for a topic:
             * its INFO entry and the start of its text, so a run shows which entry a speaker greeted with */
            char head[49];int i;
            for(i=0;i<48 && raw[i];i++)head[i]=raw[i]=='\n'?' ':raw[i];
            head[i]=0;
            Con_DPrintf("Dial greeting: topic %d, answer %d, INFO entry %ld: %s\n",topic,answer,
                        answer>=0 && answer<conv.answers?(long)conv.answer[answer].entry:-1L,head);
        }
        AW_GlutGreetVoice(speaker,raw);
    }
    run_result(answer,topic);
    conv.cond.choice=-1;
    topics_sync();                   /* the result's AddTopic */
    return 1;
}
static void keep_said(int entry);   /* below, with the journal's readers */
/* ANSWER of TOPIC shown under HEADING (NULL: the topic's name), its result run; JOURNAL: a Topic answer also goes on
 * the journal's topic page (a service refusal does not: OpenMW checkServiceRefused) */
static void answer_with(int topic,int answer,const char *heading,int journal){
    int k=AW_DialFind(&conv,topic);
    char name[NAME_CHARS];
    /* an empty HEADING: the line above is the heading already (a picked choice, DIALOGUE-CHOICE-LINE-UNMARKED-60) */
    if(k<0 || answer<0){if(heading && *heading)append(heading,1);return;}
    Q_snprintf(name,sizeof(name),"%s",heading?heading:names+NAME_CHARS*k);
    if(name[0])append(name,1);
    show_answer(answer);
    {   /* the journal's topic page (OpenMW Journal::addTopic): a Topic answer, not the Info Refusal one */
        int refused=0;
        if(journal && AW_DialTopicKind(&table,topic)==AW_DIAL_KIND_TOPIC && AW_DialPick(&conv,topic,&state,&refused)==answer){
            int entry=(int)conv.answer[answer].entry,had=AW_DialHeardHas(entry),
                got=AW_DialHeardAdd(entry,topic,speaker?pr_strings+speaker->v.netname:"");
            if(got==2)Con_DPrintf("Journal: the topic pages are full (12000 entries); the oldest entry of a topic with a newer one gave way\n");
            else if(!got)Con_DPrintf("Journal: no memory for a topic page entry\n");
            /* JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67: a new entry keeps its text as said now (OpenMW Topic::addEntry: an
             * entry already on the page keeps its first text) */
            if(got && !had)keep_said(entry);
        }
    }
    run_result(answer,topic);
    conv.cond.choice=-1;             /* a choice holds for the one answer it picks */
    topics_sync();                   /* the result's AddTopic */
    refresh();
}
/* DBG-AUTODIALOGUE-73: what the window asked last, for dbg autodialogue's outcome check (aw_autodial.c,
 * AW_DialAsked): a topic (a list row, a link, Enter) or a Choice row (from 1), its answer's INFO entry, and a count */
static unsigned long asked_count;
static int asked_topic=-1,asked_choice;
static long asked_entry=-1;
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_events.h; NULL while dbg events dialogue is off): the window opened, a topic
 * asked, a Choice taken; OPENED_HOW what opens the next windows (AW_DialWindowOpenedBy) */
void (*aw_event_dialogue)(int what,const char *how,const char *speaker,unsigned long reference,const char *topic,
                          int choice,long entry);
/* TRANSACTIONS-AS-ORIGINAL-75 (aw_events.h; NULL while dbg events dialogue is off): an offer on a barter page */
void (*aw_event_barter)(const char *speaker,unsigned long reference,const char *item,int buying,int asked,int offered,
                        int roll,float chance,int accepted);
static char opened_how[128],open_how[128];   /* the next open's opener; the last open's (AW_DialWindowOpen takes it) */
void AW_DialWindowOpenedBy(const char *how){Q_snprintf(opened_how,sizeof(opened_how),"%s",how?how:"");}
/* the name of the table's TOPIC: the conversation's own list, else read from the table (a greeting's) */
static void topic_name_of(int topic,char *out,int size){
    int k=topic>=0?AW_DialFind(&conv,topic):-1;
    out[0]=0;
    if(k>=0)Q_snprintf(out,size,"%s",names+NAME_CHARS*k);
    else if(topic>=0 && !AW_DialWindowTopicName(topic,out,size))out[0]=0;
    out[size-1]=0;
}
static void asked(int topic,int choice_row,int answer){
    asked_count++;asked_topic=topic;asked_choice=choice_row;
    asked_entry=answer>=0 && answer<conv.answers?(long)conv.answer[answer].entry:-1L;
    if(aw_event_dialogue){   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the topic or the Choice taken */
        char name[NAME_CHARS];
        if(choice_row>0 && choice_row<=CHOICES)
            aw_event_dialogue(2,NULL,speaker_record,speaker_reference,choice_text[choice_row-1],choice_number[choice_row-1],
                              asked_entry);
        else{topic_name_of(topic,name,sizeof(name));
             aw_event_dialogue(1,NULL,speaker_record,speaker_reference,name,0,asked_entry);}
    }
}
static void answer_of(int topic,const char *heading){
    int a=AW_DialFind(&conv,topic)<0?-1:AW_DialAnswer(&conv,topic,&state);
    /* DBG-AUTODIALOGUE-73: the answer picked, as the file's INFO entry index (the receipt's response id) */
    Con_DPrintf("Dial answer: topic %d, answer %d, INFO entry %ld\n",topic,a,a>=0 && a<conv.answers?(long)conv.answer[a].entry:-1L);
    asked(topic,0,a);
    answer_with(topic,a,heading,1);
}
static void ask_topic(int topic){answer_of(topic,NULL);}
/* Training (OpenMW TrainingWindow): the speaker's three best skills, each at iTrainingMod x the player's base
 * skill, then the barter offer; one that costs more than the player's gold is greyed out */
static void training_open(void){
    aw_dial_person_t player,npc;int fight,flee,i;
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    AW_MwscriptNpcSkills(speaker_record,speaker_reference,train_npc);
    train_count=AW_DialTrainingPicks(train_npc,AW_DIAL_SKILLS,train_skill);
    for(i=0;i<train_count;i++){
        /* MAGIC-STAT-EFFECTS-IN-RULES-72: the base skill (trainingwindow.cpp 119); a Fortify Skill no longer raises it */
        train_price[i]=AW_DialTrainingPrice(&table,AW_MwscriptPlayerSkillBase(train_skill[i]),&player,&npc,disposition);
        Q_snprintf(train_label[i],sizeof(train_label[i]),"%s - %d%s",
                   T(AW_DIAL_TEXT_SKILL0+train_skill[i],skill_names[train_skill[i]]),train_price[i],T(AW_DIAL_TEXT_GP,"gp"));
    }
    mode=2;refresh();
}
/* Barter (BARTER-UI-ICONS-62): the Barter window (aw_barterwin.c, docs/BARTER_WINDOW.md) on page 4. The merchant's grid
 * holds only what his Barter flags buy, the player's grid everything he carries, the things the merchant does not take
 * refused when chosen (BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: aw_barterwin.c AW_BarterWinBuys, OpenMW Class::canSell;
 * the window's AW_BW_REFUSE); a thing chosen goes into the offer, the offer is haggled as a whole (OpenMW 0.53
 * mwgui/tradewindow.cpp updateOffer and onOfferButtonClicked), and an accepted offer moves every thing in it and the
 * gold, then the window closes back to the conversation's topics, as OpenMW removes GM_Barter. */
const char *AW_InventoryBoundLine(const char *id);   /* aw_inventory.c: a bound item's refusal line, NULL else */
/* the window's kind of the record ID (aw_barterwin.h AW_BW_KIND_*, the sort's order, sortfilteritemmodel.cpp
 * getTypeOrder) from the item table's category CATEGORY and, for the table's Misc, its row: apparatus, a light, a
 * lockpick, a probe and a repair tool are kinds of their own there (the table holds them all as Misc); *NEVER 1 for a
 * key or gold, which no merchant buys (misc.cpp canSell). A record the table cannot read stays plain Misc. */
static int bw_kind_of(const char *id,int category,int *never){
    /* misc.cpp isGold: these five ids only (the cursed gold of the shrines is a misc thing like any other) */
    static const char *const gold[5]={"gold_001","gold_005","gold_010","gold_025","gold_100"};
    aw_inventory_item_t it;int i;
    *never=0;
    switch(category){
    case AW_INV_WEAPON:return AW_BW_KIND_WEAPON;
    case AW_INV_ARMOUR:return AW_BW_KIND_ARMOR;
    case AW_INV_CLOTHING:return AW_BW_KIND_CLOTHING;
    case AW_INV_POTION:return AW_BW_KIND_POTION;
    case AW_INV_INGREDIENT:return AW_BW_KIND_INGREDIENT;
    case AW_INV_BOOK:return AW_BW_KIND_BOOK;
    }
    for(i=0;i<5;i++)if(!Q_strcasecmp((char *)id,(char *)gold[i])){*never=1;return AW_BW_KIND_MISC;}
    if(!AW_InventoryRead(id,&it))return AW_BW_KIND_MISC;
    if(it.flags&AW_INV_TOOL){
        if(it.tool_kind==AW_TOOL_PICK)return AW_BW_KIND_LOCKPICK;
        if(it.tool_kind==AW_TOOL_PROBE)return AW_BW_KIND_PROBE;
        if(it.tool_kind==AW_TOOL_REPAIR)return AW_BW_KIND_REPAIR;
    }
    if((it.flags&AW_INV_ALCHEMY) && it.alchemy_kind==AW_ALCHEMY_APPARATUS)return AW_BW_KIND_APPARATUS;
    if(it.flags&AW_INV_LIGHT)return AW_BW_KIND_LIGHT;
    if(it.flags&AW_INV_KEY)*never=1;
    return AW_BW_KIND_MISC;
}
/* TRANSACTIONS-AS-ORIGINAL-75: a price the player paid the speaker goes into its gold, as OpenMW's services do
 * (merchantrepair.cpp 167, spellbuyingwindow.cpp 193, spellcreationdialog.cpp 661, trainingwindow.cpp 201,
 * travelwindow.cpp 197, enchanting.cpp 414: the gold pool plus the price) */
static void paid(int price){
    if(!AW_MwscriptMerchantPaid(speaker_record,speaker_reference,price))Con_Printf("Dialogue: no memory to keep the speaker's gold.\n");
}
/* DBG-GOLD-TRANSACTION-LOG-75: a service's words for dbg transactionlog's line (aw_state.h AW_TX_CAUSE): what was
 * bought, the speaker and the speaker's gold before and after the price that paid() puts into it. Called only while the
 * log is on (aw_tx_item set); a service is a deal (what the player gave for it, the item it made when it made one), so
 * SERVICE_CAUSE opens one and the service's change is followed by AW_TX_SERVICE_END on every way. */
static void service_cause(const char *what,const char *name,int price){
    long gold=(long)AW_MwscriptMerchantGold(speaker_record,speaker_reference);
    AW_TxCause("%s%s%s from %s (reference %lu), %d gold; the speaker's gold %ld -> %ld",what,name && name[0]?" ":"",
                 name?name:"",speaker_record,speaker_reference,price,gold,gold+price);
}
#define SERVICE_CAUSE(what,name,price) do{if(aw_tx_item){AW_TxDealOpen();service_cause(what,name,price);}}while(0)
/* BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75: the window's words, the game's barter lines and the two disposition values,
 * read in ONE pass of levelup/settings.txt when the window opens (aw_levelup.c AW_LevelupGameRead); an offer reads no
 * file (before, each line and value at an offer opened and scanned the file: a frame of about two seconds in the dev7
 * run). FALLBACK: the window's English when the image lacks a line. */
enum {BWT_ALL,BWT_WEAPON,BWT_APPAREL,BWT_MAGIC,BWT_MISC,BWT_TOTAL_COST,BWT_TOTAL_SOLD,BWT_YOUR_GOLD,BWT_SELLER_GOLD,
      BWT_OFFER,BWT_CANCEL,BWT_MAX_SALE,BWT_INVENTORY,BWT_CANNOT_AFFORD,BWT_MERCHANT_CANNOT,BWT_NOTHING,BWT_REFUSED,
      BWT_MINE,BWT_SUMMONED,BWT_NOT_BOUGHT,BWT_HOW_MANY_BUY,BWT_HOW_MANY_SELL,BWT_TEXTS};
/* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: sBarterDialog9 (a summoned thing chosen) and sBarterDialog4 (a thing the
 * merchant does not buy), OpenMW 0.53 inventorywindow.cpp 304-322; read at the open with the rest, none at the press.
 * BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: the count box's question, sQuanityMenuMessage02 for a thing of the merchant's
 * (tradewindow.cpp 306) and sQuanityMenuMessage01 for one of the player's (inventorywindow.cpp 343-344) */
static const char *const bw_keys[BWT_TEXTS]={"sAllTab","sWeaponTab","sApparelTab","sMagicTab","sMiscTab","sTotalCost",
    "sTotalSold","sYourGold","sSellerGold","sBarterDialog8","sCancel","sMaxSale","sInventory","sBarterDialog1",
    "sBarterDialog2","sBarterDialog11","sNotifyMessage9","sNotifyMessage49","sBarterDialog9","sBarterDialog4",
    "sQuanityMenuMessage02","sQuanityMenuMessage01"};
static const char *const bw_fallback[BWT_TEXTS]={"All","Weapons","Apparel","Magic","Misc","Total Cost","Total Sold",
    "Your Gold","Seller Gold","Offer","Cancel","Max Sale","Inventory","You cannot afford this transaction.",
    "I cannot afford this transaction.","Choose something to trade first.","Your offer is refused.","That %s is mine.",
    "You cannot sell summoned items.","The merchant does not buy this kind of item.","Buy how many?","Sell how many?"};
#define BW_TEXT 96
static char (*bw_text)[BW_TEXT];                 /* heap while the window is open */
static float bw_disp[2]={-1.0f,1.0f};            /* iBarterFailDisposition, iBarterSuccessDisposition (read at the open) */
static const char *bw_word(int i){return bw_text && bw_text[i][0]?bw_text[i]:bw_fallback[i];}
/* TRANSACTIONS-AS-ORIGINAL-75: an offer changes an NPC merchant's disposition for this conversation by
 * iBarterSuccessDisposition (accepted, 1 in Morrowind.esm) or iBarterFailDisposition (refused, -1): OpenMW 0.53
 * mwgui/tradewindow.cpp 449-456, DialogueManager::applyBarterDispositionChange (the current one, written as its own; the
 * goodbye writes the original and the persuasions' permanent change back, as the original game does; OpenMW keeps it
 * only with a setting off by default); none for a creature (isNpc). The values as the window's open read them. */
static void barter_disposition(int accepted){
    if(!person)return;
    disposition_sync();current_base+=(int)bw_disp[accepted?1:0];
    AW_MwscriptSetSpeakerDisposition(speaker_record,speaker_reference,current_base);
    dispose();
}
/* a line for the player: over the Barter window a few seconds while it is open; in the conversation's text only when no
 * window is there. MUDCRAB-MERCHANT-MARK-RECALL-MONEY-75: until v0.0.75-dev12 (5b65ff087) every window line went into
 * the conversation as well (a habit of the Barter pages before the window, BARTER-UI-ICONS-62), so after a Cancel the
 * topics' text still read "I don't buy that item." or "Your offer is refused." under the merchant's last answer; found
 * reading the creature merchants' barter path against OpenMW, not in a play run. OpenMW 0.53 sends these lines through
 * WindowManager::messageBox (mwgui/tradewindow.cpp 405-461), which adds to the dialogue only in GM_Dialogue
 * (windowmanagerimp.cpp 829-840) and the trade window runs in GM_Barter (dialogue.cpp 447): a floating message, never the
 * conversation. tests/test_barterwin.py test_a_window_line_stays_out_of_the_conversation */
static void bw_tell(const char *line){
    if(bwin)AW_BarterWinStatus(bwin,line,realtime+AW_MsgBoxSeconds(line));
    else append(line,0);
}
static int bw_on(void){return bwin && bview && active && mode==4;}
static void bw_free(void){
    int s;
    free(bwin);bwin=NULL;free(bview);bview=NULL;free(bw_pics);bw_pics=NULL;free(bw_text);bw_text=NULL;
    free(bw_cache);bw_cache=NULL;
    for(s=0;s<AW_BW_SIDES;s++){free(bitem[s]);bitem[s]=NULL;free(bextra[s]);bextra[s]=NULL;}
}
/* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: the player's gold as a thing of his grid, after his other things (OpenMW
 * 0.53: the player's side is TradeItemModel(InventoryItemModel, no merchant), which leaves no gold out; the merchant
 * never buys it, misc.cpp canSell). AW_MwscriptPlayerWares leaves it out for its other callers. 1 when there is room */
static int bw_gold_ware(aw_dial_ware_t *w){
    aw_inventory_item_t it;int gold=AW_MwscriptPlayerGold(0);
    if(gold<1)return 0;
    memset(w,0,sizeof(*w));
    Q_snprintf(w->id,sizeof(w->id),"%s",AW_GOLD_ID);
    if(AW_InventoryRead(AW_GOLD_ID,&it)){
        Q_snprintf(w->name,sizeof(w->name),"%s",it.name[0]?it.name:AW_GOLD_ID);w->value=it.value;w->category=it.category;}
    else{Q_snprintf(w->name,sizeof(w->name),"%s","Gold");w->value=1;w->category=AW_INV_MISC;}
    w->count=gold;w->row=-1;
    return 1;
}
/* BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75: what the page's open costs, a console line each open (as the conversation's
 * "window open in" line): the milliseconds, the disk wait in them (aw_spike.h: every file call of the frame, the reads
 * of the files kept open included, which the long-frame line does not name), the actor table's reads (aw_actorstate.c
 * fetch) and their disk wait (aw_mwhost.c actor_read), the area tables' narrow loads (aw_inventory.c area_narrow) and
 * their time, and the searches on disk for what no loaded area holds (items.awi, focus.awf, the placed ids, the
 * pictures), by its phases: the window's words, the two persons, each side's things (its stock read, then their kinds
 * and prices), the window drawn. Clock and counter reads only: nothing read, nothing kept. */
#ifdef AMIGA
#define bw_disk_wait() (aw_wait_time[AW_WAIT_DISK])
#else
#define bw_disk_wait() 0.0   /* a host build has no wait counter (aw_combat.c disk_wait) */
#endif
typedef struct {double t,disk,actor_wait,narrow_time;unsigned long reads,narrow,searches;} bw_cost_t;
static void bw_cost_now(bw_cost_t *c){
    unsigned long a[6];
    AW_AreaStats(a);
    c->t=Sys_FloatTime();c->disk=bw_disk_wait();c->reads=AW_ActorStateStats()->reads;c->narrow=a[3];
    c->actor_wait=AW_MwscriptActorWait();c->narrow_time=AW_AreaNarrowSeconds();c->searches=AW_AreaFallbacks();
}
#define BW_MS(x) ((int)((x)*1000))
/* " NAME ms/disk ms/actor reads/actor ms/narrow loads/narrow ms/searches" from FROM to TO, added to OUT (CAPACITY
 * bytes) at *AT */
static void bw_cost_part(char *out,int capacity,int *at,const char *name,const bw_cost_t *from,const bw_cost_t *to){
    int n;
    if(*at>=capacity-1)return;
    n=snprintf(out+*at,(size_t)(capacity-*at)," %s %d/%d/%lu/%d/%lu/%d/%lu",name,BW_MS(to->t-from->t),
               BW_MS(to->disk-from->disk),to->reads-from->reads,BW_MS(to->actor_wait-from->actor_wait),
               to->narrow-from->narrow,BW_MS(to->narrow_time-from->narrow_time),to->searches-from->searches);
    *at=n<0?capacity-1:*at+n>=capacity?capacity-1:*at+n;
}
/* SIDE's things from the merchant's stock (AW_MwscriptStock: his own, his containers' and shelves') or the player's
 * (AW_MwscriptPlayerWares and his gold), read into TMP, each with the merchant's price for one (aw_dial.c
 * AW_DialTradePrice: the 75 % hold of OpenMW's updateOffer; a creature's own price uncapped). Never the werewolf robe
 * (WEREWOLF-BODY-63; OpenMW showsInInventory). BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75, as OpenMW 0.53's two models:
 * the merchant's grid only what his Barter flags buy (tradeitemmodel.cpp update 168-219: gold, keys and the kinds he
 * does not buy left out); the player's grid everything he carries (inventorywindow.cpp 173: the trade model without a
 * merchant), a summoned thing (MAGIC-BOUND-ITEMS-NOT-GIVEN-72) and a thing the merchant does not buy marked refused,
 * the window refusing it when chosen (304-322). Before, the player's grid left both out, so his gold, his keys and
 * every kind the merchant does not buy were missing from it. */
static int bw_fill(int side,aw_dial_ware_t *tmp,const aw_dial_person_t *player,const aw_dial_person_t *npc,
                   bw_cost_t *stocked){
    int i,n,k=0,kind,never,buys;
    n=side==AW_BW_MERCHANT?AW_MwscriptStock(speaker_record,speaker_reference,tmp,AW_BW_ROWS):AW_MwscriptPlayerWares(tmp,AW_BW_ROWS);
    if(side==AW_BW_PLAYER && n<AW_BW_ROWS && bw_gold_ware(&tmp[n]))n++;
    bw_cost_now(stocked);   /* the open's line: the stock read apart from the kinds and prices */
    for(i=0;i<n;i++){
        aw_bw_item_t *it=&bitem[side][k];
        if(AW_WERE_ROBE_ID(tmp[i].id))continue;
        kind=bw_kind_of(tmp[i].id,tmp[i].category,&never);
        buys=AW_BarterWinBuys(services,kind,tmp[i].enchanted,never);
        if(side==AW_BW_MERCHANT && !buys)continue;
        memset(it,0,sizeof(*it));
        Q_snprintf(it->id,sizeof(it->id),"%s",tmp[i].id);Q_snprintf(it->name,sizeof(it->name),"%s",tmp[i].name);
        it->kind=kind;it->enchanted=tmp[i].enchanted!=0;it->value=tmp[i].value;it->count=tmp[i].count;
        if(side==AW_BW_PLAYER)
            it->refused=AW_InventoryBoundLine(tmp[i].id)?AW_BW_REFUSE_SUMMONED:!buys?AW_BW_REFUSE_NOT_BOUGHT:AW_BW_REFUSE_NONE;
        it->price=AW_DialTradePrice(&table,tmp[i].value,side==AW_BW_MERCHANT,player,npc,disposition);
        memset(&bextra[side][k],0,sizeof(bextra[side][k]));
        bextra[side][k].row=(short)tmp[i].row;bextra[side][k].category=(unsigned char)tmp[i].category;
        bextra[side][k].wear=1.0f;
        if(side==AW_BW_PLAYER && tmp[i].worn){   /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the worn copies, a cell apart */
            it->worn=tmp[i].worn;bextra[side][k].worn=(unsigned char)tmp[i].worn;
            (void)AW_InventoryWornCopies(&aw_state,tmp[i].id,&bextra[side][k].wear,NULL);
        }
        k++;
    }
    return k;
}
/* thing K of SIDE as the trade takes it */
static void bw_ware_of(int side,int k,aw_dial_ware_t *w){
    const aw_bw_item_t *it=&bitem[side][k];
    memset(w,0,sizeof(*w));
    Q_snprintf(w->id,sizeof(w->id),"%s",it->id);Q_snprintf(w->name,sizeof(w->name),"%s",it->name);
    w->value=it->value;w->category=bextra[side][k].category;w->enchanted=it->enchanted;w->count=it->count;
    w->row=bextra[side][k].row;w->worn=it->worn;w->serial=bextra[side][k].serial;
}
/* the merchant's offer for what is in the offer, at the disposition now (OpenMW updateOffer 613-639: each stack's price
 * from its whole value, getEffectiveValue x count, through the barter offer with the 75 % hold; the player's things
 * added, the merchant's taken off) and whether anything is in it */
static int bw_merchant_offer(int *any){
    aw_dial_person_t player,npc;int fight,flee,s,k,mo=0,base,price;
    *any=0;
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    for(s=0;s<AW_BW_SIDES;s++)for(k=0;k<bview->count[s];k++){
        const aw_bw_item_t *it=&bitem[s][k];
        if(it->offered<1)continue;
        *any=1;base=it->value*it->offered;
        price=AW_DialTradePrice(&table,base,s==AW_BW_MERCHANT,&player,&npc,disposition);
        mo+=s==AW_BW_MERCHANT?-price:price;
    }
    return mo;
}
/* the offer changed (a thing in or out, the disposition): the merchant's offer again, the player's moved by as much
 * (aw_barterwin.c AW_BarterWinOfferChanged), the purses read, the grids kept */
static void bw_changed(void){
    int any,mo=bw_merchant_offer(&any);
    AW_BarterWinOfferChanged(bview,mo,any);
    bview->player_gold=AW_MwscriptPlayerGold(0);
    bview->merchant_gold=AW_MwscriptMerchantGold(speaker_record,speaker_reference);
    AW_BarterWinRefresh(bwin);
}
/* the thing's own Up sound as it goes into the offer or out of it (OpenMW 0.53 tradewindow.cpp 321-325 and
 * inventorywindow.cpp 430-435 sellItem: getUpSoundId, either way) */
static void bw_item_sound(const char *id){
    aw_inventory_item_t it;const char *s;
    if(aw_worldui_sound && AW_InventoryRead(id,&it) && (s=AW_InventoryItemSound(&it,1))!=NULL)(void)aw_worldui_sound(s);
}
/* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the player's worn copies of cell K taken off as they are offered, WANT of them in
 * the offer now (OpenMW 0.53 mwgui/inventorywindow.cpp sellItem 430-432, ensureSelectedItemUnequipped 383-414:
 * unequipItemQuantity; a stack, the ammunition slot's, comes off only when all of it is offered, the rest staying worn
 * else). Returned to the grid they stay off, as there. The fight's sheet follows, as the inventory's own taking off;
 * no sound of its own (the Up sound of the offer is the one there). */
static void bw_take_off(int k,int want){
    aw_bw_item_t *it=&bitem[AW_BW_PLAYER][k];bw_extra_t *e=&bextra[AW_BW_PLAYER][k];uint32_t serial;
    if(e->worn==2)want=want>=it->count?1:0;   /* the stack: its one slot, when all of it is offered */
    if(e->off>=want)return;
    AW_CombatEquipmentStore();
    while(e->off<want && AW_InventoryTakeOffOne(&aw_state,it->id,&serial)){e->off++;if(serial)e->serial=serial;}
    AW_CombatEquipmentChanged();
    if(e->worn==2?e->off>0:e->off>=it->count)it->worn=-1;   /* none of the cell worn now: its plain picture */
}
static void bw_put(int side,int k,int n){
    aw_bw_item_t *it=&bitem[side][k];
    if(n>it->count-it->offered)n=it->count-it->offered;
    if(n<1 || it->refused)return;   /* a refused thing never goes in (the window refuses it first: bw_refuse) */
    if(side==AW_BW_PLAYER && bextra[side][k].worn)bw_take_off(k,it->offered+n);
    it->offered+=n;bw_item_sound(it->id);bw_changed();
}
static int bw_pending_side,bw_pending_k;
static void bw_counted(int n){if(bw_on())bw_put(bw_pending_side,bw_pending_k,n);}
/* into the offer: one, or of a stack as many as the count box says (OpenMW 0.53 tradewindow.cpp onItemSelected 292-317
 * and inventorywindow.cpp 299-352: the count dialog for a count above 1; the inventory's own count box, aw_worldui.c).
 * BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: the box asks with the game's question over the thing's name (sQuanityMenuMessage02
 * buying, 01 selling), and as there Ctrl takes one and Shift the whole stack without the box */
static void bw_take(int side,int k){
    aw_bw_item_t *it=&bitem[side][k];int left=it->count-it->offered;
    if(left<1)return;
    if(left>1 && keydown[K_CTRL]){bw_put(side,k,1);return;}
    if(left>1 && keydown[K_SHIFT]){bw_put(side,k,left);return;}
    if(left>1){
        bw_pending_side=side;bw_pending_k=k;
        if(AW_WorldUICountBoxAsk(bw_word(side==AW_BW_MERCHANT?BWT_HOW_MANY_BUY:BWT_HOW_MANY_SELL),it->name,left,bw_counted))
            return;
    }
    bw_put(side,k,1);
}
static void bw_return(int side,int k){
    aw_bw_item_t *it=&bitem[side][k];
    if(it->offered<1)return;
    it->offered=0;bw_item_sound(it->id);bw_changed();
}
/* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: a thing of the player's the merchant does not take, chosen: the thing's
 * own Down sound and the game's line, nothing into the offer and no count box (OpenMW 0.53 inventorywindow.cpp 304-322:
 * playSound(getDownSoundId), messageBox sBarterDialog9 for a summoned thing, else sBarterDialog4) */
static void bw_refuse(int side,int k){
    const aw_bw_item_t *it=&bitem[side][k];aw_inventory_item_t x;const char *s;
    if(aw_worldui_sound && AW_InventoryRead(it->id,&x) && (s=AW_InventoryItemSound(&x,0))!=NULL)(void)aw_worldui_sound(s);
    bw_tell(bw_word(it->refused==AW_BW_REFUSE_SUMMONED?BWT_SUMMONED:BWT_NOT_BOUGHT));
}
/* Cancel, Esc or an accepted offer: back to the conversation's topics, the offer dropped (OpenMW TradeWindow::exit) */
static void bw_close(void){bw_free();mode=0;refresh();}
static void bw_open(void){
    static const char *const values[2]={"iBarterFailDisposition","iBarterSuccessDisposition"};
    aw_dial_person_t player,npc;int fight,flee,s,i;aw_dial_ware_t *tmp;float v[2]={-1.0f,1.0f};unsigned char found[2]={0,0};
    const char *who=speaker?pr_strings+speaker->v.netname:"";
    bw_cost_t c[3+AW_BW_SIDES],stocked[AW_BW_SIDES];char cost[480];int at=0;
    bw_cost_now(&c[0]);
    bw_free();
    bwin=(aw_barterwin_t *)AW_TryCalloc(1,sizeof(aw_barterwin_t));bview=(aw_bw_view_t *)AW_TryCalloc(1,sizeof(aw_bw_view_t));
    for(s=0;s<AW_BW_SIDES;s++){
        bitem[s]=(aw_bw_item_t *)AW_TryMalloc(sizeof(aw_bw_item_t)*AW_BW_ROWS);
        bextra[s]=(bw_extra_t *)AW_TryMalloc(sizeof(bw_extra_t)*AW_BW_ROWS);
    }
    tmp=(aw_dial_ware_t *)AW_TryMalloc(sizeof(aw_dial_ware_t)*AW_BW_ROWS);
    if(!bwin || !bview || !bitem[0] || !bitem[1] || !bextra[0] || !bextra[1] || !tmp){
        free(tmp);bw_free();append("(Barter: not enough memory for its window.)",0);return;}
    /* no pictures or words without their memory: empty frames, the English words */
    bw_pics=(struct bw_pics_s *)AW_TryCalloc(1,sizeof(struct bw_pics_s));
    if((bw_cache=(struct bw_info_s *)AW_TryCalloc(1,sizeof(struct bw_info_s)))!=NULL)bw_cache->side=-1;   /* no box without it */
    if((bw_text=(char (*)[BW_TEXT])AW_TryCalloc(BWT_TEXTS,BW_TEXT))!=NULL)
        (void)AW_LevelupGameRead(bw_keys,BWT_TEXTS,bw_text[0],BW_TEXT,values,2,v,found);
    for(i=0;i<2;i++)bw_disp[i]=found[i]?v[i]:i?1.0f:-1.0f;
    bw_cost_now(&c[1]);
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    bw_cost_now(&c[2]);
    for(s=0;s<AW_BW_SIDES;s++){
        bview->count[s]=bw_fill(s,tmp,&player,&npc,&stocked[s]);bview->item[s]=bitem[s];bw_cost_now(&c[3+s]);}
    free(tmp);
    Q_snprintf(bview->title,sizeof(bview->title),"%s: %s",T(AW_DIAL_TEXT_BARTER,"Barter"),who);
    Q_snprintf(bview->side_name[AW_BW_MERCHANT],sizeof(bview->side_name[0]),"%s",who);
    Q_snprintf(bview->side_name[AW_BW_PLAYER],sizeof(bview->side_name[0]),"%s",bw_word(BWT_INVENTORY));
    for(i=0;i<5;i++)bview->word[AW_BW_W_ALL+i]=bw_word(BWT_ALL+i);
    bview->word[AW_BW_W_TOTAL_COST]=bw_word(BWT_TOTAL_COST);bview->word[AW_BW_W_TOTAL_SOLD]=bw_word(BWT_TOTAL_SOLD);
    bview->word[AW_BW_W_YOUR_GOLD]=bw_word(BWT_YOUR_GOLD);bview->word[AW_BW_W_SELLER_GOLD]=bw_word(BWT_SELLER_GOLD);
    bview->word[AW_BW_W_OFFER]=bw_word(BWT_OFFER);bview->word[AW_BW_W_CANCEL]=bw_word(BWT_CANCEL);
    bview->word[AW_BW_W_MAX_SALE]=bw_word(BWT_MAX_SALE);
    AW_BarterWinOpen(bwin,bview);
    mode=4;
    bw_changed();
    refresh();
    {bw_cost_t end;bw_cost_now(&end);
     bw_cost_part(cost,(int)sizeof(cost),&at,"words",&c[0],&c[1]);bw_cost_part(cost,(int)sizeof(cost),&at,"persons",&c[1],&c[2]);
     for(s=0;s<AW_BW_SIDES;s++){
         const bw_cost_t *from=&c[2+s];   /* the side before's end: the persons' for the first */
         bw_cost_part(cost,(int)sizeof(cost),&at,s==AW_BW_MERCHANT?"merchant-stock":"player-stock",from,&stocked[s]);
         bw_cost_part(cost,(int)sizeof(cost),&at,s==AW_BW_MERCHANT?"merchant-prices":"player-prices",&stocked[s],&c[3+s]);
     }
     bw_cost_part(cost,(int)sizeof(cost),&at,"window",&c[2+AW_BW_SIDES],&end);
     Con_Printf("Barter: page open in %d ms (disk %d ms, actor reads %lu in %d ms, narrow loads %lu in %d ms, searches "
                "%lu); ms/disk ms/actor reads/actor ms/narrow loads/narrow ms/searches:%s\n",BW_MS(end.t-c[0].t),
                BW_MS(end.disk-c[0].disk),end.reads-c[0].reads,BW_MS(end.actor_wait-c[0].actor_wait),
                end.narrow-c[0].narrow,BW_MS(end.narrow_time-c[0].narrow_time),end.searches-c[0].searches,cost);}
}
/* the things offered on one side (dbg transactionlog's barter line) */
static int bw_offered(int side){
    int k,n=0;
    for(k=0;k<bview->count[side];k++)if(bitem[side][k].offered>0)n+=bitem[side][k].offered;
    return n;
}
/* OpenMW onOfferButtonClicked 388-481, in its order: something in the offer (sBarterDialog11), the player able to pay
 * (sBarterDialog1), the merchant (sBarterDialog2), a thing stolen from the merchant or its faction taken back
 * (sNotifyMessage49, the confiscation and the theft, the conversation ended), the haggle over the whole offer (aw_dial.c
 * AW_DialHaggleBalance: AW_DialHaggle's rule on the amounts) with the disposition's change either way, sNotifyMessage9
 * on a refusal (the offer stays for another try); accepted: every thing moved (aw_mwhost.c AW_MwscriptTrade, at no
 * price each), then the balance in gold both ways, "Item Gold Up", the Mercantile use by the share haggled, and the
 * window closes */
static void bw_offer(void){
    aw_dial_person_t player,npc;int fight,flee,s,k,n,answer,roll=0,mo,balance,first=-1,first_side=0,all=1,done_mo=0;
    float x=0;aw_dial_ware_t ware;long merchant_before=0;
    /* the merchant's offer as the last change made it: OpenMW recomputes it only when a thing moves (updateOffer), so a
     * refusal's disposition change shows in it from the next thing moved on */
    mo=bview->merchant_offer;balance=bview->balance;
    for(s=0;s<AW_BW_SIDES && first<0;s++)for(k=0;k<bview->count[s];k++)if(bitem[s][k].offered>0){first=k;first_side=s;break;}
    if(first<0){bw_tell(bw_word(BWT_NOTHING));return;}
    if(balance<0 && AW_MwscriptPlayerGold(0)<-balance){bw_tell(bw_word(BWT_CANNOT_AFFORD));return;}
    if(balance>0 && AW_MwscriptMerchantGold(speaker_record,speaker_reference)<balance){bw_tell(bw_word(BWT_MERCHANT_CANNOT));return;}
    for(k=0;k<bview->count[AW_BW_PLAYER];k++){
        const aw_bw_item_t *it=&bitem[AW_BW_PLAYER][k];char line[160];const char *form=bw_word(BWT_MINE),*at;
        if(it->offered<1 || !AW_MwscriptStolenFrom(speaker_record,speaker_reference,it->id))continue;
        at=strstr(form,"%s");   /* the name put in where the game's line has it, never the line as a format */
        if(at)Q_snprintf(line,sizeof(line),"%.*s%s%s",(int)(at-form),form,it->name,at+2);
        else Q_snprintf(line,sizeof(line),"%s",form);
        bw_ware_of(AW_BW_PLAYER,k,&ware);
        (void)AW_MwscriptConfiscate(speaker_record,speaker_reference,&ware,it->offered);
        AW_UIPickupNotice(line,AW_MsgBoxSeconds(line));
        bw_close();leave_after=1;
        return;
    }
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    answer=AW_DialHaggleBalance(&table,mo,balance,&player,&npc,disposition,0,&x);
    if(answer==AW_HAGGLE_ACCEPTED || answer==AW_HAGGLE_REFUSED)
        answer=AW_DialHaggleBalance(&table,mo,balance,&player,&npc,disposition,roll=AW_Roll(100)+1,&x);
    if(aw_event_barter)aw_event_barter(speaker_record,speaker_reference,bitem[first_side][first].id,mo<0,mo<0?-mo:mo,
                                       balance<0?-balance:balance,roll,x,answer>0);
    if(answer<=0){   /* refused: the disposition falls, sNotifyMessage9; the offer stays for another try */
        barter_disposition(0);bw_tell(bw_word(BWT_REFUSED));
        return;
    }
    /* DBG-GOLD-TRANSACTION-LOG-75: the offer is one deal: every thing moved (AW_MwscriptTrade names each "bought from"
     * or "sold to") and the balance, summed up with what the player gave and received and the merchant's gold */
    if(aw_tx_item){merchant_before=(long)AW_MwscriptMerchantGold(speaker_record,speaker_reference);AW_TxDealOpen();}
    for(s=0;s<AW_BW_SIDES;s++)for(k=0;k<bview->count[s];k++){
        aw_bw_item_t *it=&bitem[s][k];
        if(it->offered<1)continue;
        bw_ware_of(s,k,&ware);
        for(n=0;n<it->offered;n++){
            if(s==AW_BW_MERCHANT)ware.serial=(unsigned long)n;   /* the ones of this offer moved already (AW_MwscriptTrade) */
            if(!AW_MwscriptTrade(speaker_record,speaker_reference,&ware,s==AW_BW_MERCHANT,0))break;
        }
        if(n<it->offered)all=0;
        if(n>0){   /* what moved, at the merchant's own offer for it (the whole offer's balance when all moved) */
            int price=AW_DialTradePrice(&table,it->value*n,s==AW_BW_MERCHANT,&player,&npc,disposition);
            done_mo+=s==AW_BW_MERCHANT?-price:price;
        }
    }
    if(!all){append("(The merchant cannot take more kinds of things in this build: only part of the offer was traded.)",0);
             balance=done_mo;}
    /* the gold (tradewindow.cpp 469-475): the balance to the player, out of the merchant's gold; dbg transactionlog's
     * line names the merchant and its gold before and after (DBG-GOLD-TRANSACTION-LOG-75) */
    if(aw_tx_item){
        long gold=(long)AW_MwscriptMerchantGold(speaker_record,speaker_reference);
        AW_TxCause("barter with %s (reference %lu): the offer's balance (%s first); the merchant's gold %ld -> %ld",
                     speaker_record,speaker_reference,bitem[first_side][first].id,gold,gold-balance);
    }
    AW_MwscriptPlayerGold(balance);
    AW_TX_CAUSE_END();
    if(!AW_MwscriptMerchantPaid(speaker_record,speaker_reference,-balance))Con_Printf("Barter: no memory to keep the merchant's gold.\n");
    AW_TX_DEAL_CLOSE(("barter with %s (reference %lu): %d bought, %d sold; the merchant's gold %ld -> %ld",speaker_record,
                      speaker_reference,bw_offered(AW_BW_MERCHANT),bw_offered(AW_BW_PLAYER),merchant_before,
                      (long)AW_MwscriptMerchantGold(speaker_record,speaker_reference)));
    /* DIALOGUE-SERVICE-SOUNDS-SILENT-73: a trade closed sounds as the original's, "Item Gold Up" (tradewindow.cpp 479,
     * after the gold has moved: a purchase and a sale alike), through the inventory window's sound player */
    if(aw_worldui_sound)(void)aw_worldui_sound("Item Gold Up");
    /* LEVEL-UP-58: Mercantile_Success on a haggle won by the roll, scaled by the share haggled (tradewindow.cpp 99-113;
     * an offer taken as the merchant's own trains nothing and draws no skill use) */
    if(answer==AW_HAGGLE_ACCEPTED)
        AW_LevelupUse(AW_LU_MERCANTILE,AW_USE_MERCANTILE_SUCCESS,
                      AW_LevelupMercantileScale(mo<0,balance<0?-balance:balance,mo<0?-mo:mo));
    barter_disposition(1);
    bw_close();   /* removeGuiMode(GM_Barter): the conversation again */
}
/* a cell's picture from its place in the cache: READ 0 draws only what the cell holds (an empty frame else: -1, the
 * window reads it in a later frame); 1 when it was read now (aw_icons.c AW_IconLoadItem: the 32 x 32 "big:" picture,
 * else the 16 x 16 at 2x) */
static void bw_empty(int x,int y){
    AW_UIFill(x,y,AW_BW_PICTURE,AW_BW_PICTURE,AW_UIColor(150,135,104));
    AW_UIFill(x+1,y+1,AW_BW_PICTURE-2,AW_BW_PICTURE-2,AW_UIColor(0,0,0));
}
static int bw_item_icon(void *ctx,int cell,const char *id,int worn,int x,int y,int read){
    aw_icon_t *t;int got=0;
    (void)ctx;
    if(!bw_pics || cell<0 || cell>=AW_BW_SIDES*AW_BW_CELLS || !id || !id[0]){bw_empty(x,y);return 0;}
    t=&bw_pics->cell[cell];
    /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the player's worn copies, as the inventory marks them (the equipped backdrop) */
    if(worn?!AW_IconHoldsItemWorn(t,id):!AW_IconHoldsItem(t,id)){
        if(!read){bw_empty(x,y);return -1;}
        if(worn)(void)AW_IconLoadItemWorn(t,id);else (void)AW_IconLoadItem(t,id);
        got=1;
    }
    if(t->ok)AW_IconDrawFit(t,x,y,AW_BW_PICTURE,AW_BW_PICTURE,AW_UIColor(0,0,0));
    else bw_empty(x,y);
    return got;
}
/* THE INFO BOX (BARTER-UI-ICONS-62): thing K of SIDE described as the inventory's information box describes a carried
 * thing (aw_iteminfo.c AW_ItemInfoCompose: the original's tooltip lines, OpenMW 0.53 mwgui/tooltips.cpp and
 * mwclass/<kind>.cpp getToolTipInfo), its condition and charge the player's own copy's on the player's grid and full on
 * the merchant's, an armour piece's rating by the player's skill of its class, an enchantment's effects with their
 * icons (one read of the effect file), a potion's, ingredient's or soul gem's lines; then the merchant's price for one.
 * Read when the thing changes (one record read, its lines, its icons), never per frame; no book text (the original's
 * tooltip has none). */
#define BW_MAGIC 768
static const aw_bw_info_t *bw_info(void *ctx,int side,int k){
    aw_inventory_item_t it;aw_iteminfo_extra_t x;const aw_bw_item_t *b;aw_bw_info_t *o;char *text,*magic,*p,*e;
    short effect[AW_ITEMINFO_EFFECTS];int left[4],line,at;
    (void)ctx;
    if(!bw_cache || !bw_on() || side<0 || side>=AW_BW_SIDES || k<0 || k>=bview->count[side])return NULL;
    o=&bw_cache->info;
    if(bw_cache->side==side && bw_cache->k==k)return o;
    bw_cache->side=side;bw_cache->k=k;memset(o,0,sizeof(*o));memset(bw_cache->ok,0,sizeof(bw_cache->ok));
    b=&bitem[side][k];
    if(!(text=(char *)AW_TryMalloc(AW_BW_INFO_LINES*AW_BW_INFO_TEXT+BW_MAGIC))){bw_cache->side=-1;return NULL;}
    magic=text+AW_BW_INFO_LINES*AW_BW_INFO_TEXT;magic[0]=0;text[0]=0;
    memset(&x,0,sizeof(x));
    if(AW_InventoryRead(b->id,&it)){
        x.count=b->count;
        if(side==AW_BW_PLAYER && aw_worldui_condition)x.condition_known=aw_worldui_condition(b->id,&x.condition);
        /* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the worn copy's own condition (its cell's, taken off or not) */
        if(side==AW_BW_PLAYER && bextra[side][k].worn){x.condition_known=1;x.condition=bextra[side][k].wear;}
        if(it.category==AW_INV_ARMOUR && it.shield_class>=0 && it.shield_class<=2 && aw_worldui_player_skill){
            static const int class_skill[3]={21,2,3};   /* Light, Medium and Heavy Armor (the skills' numbers) */
            x.skill=aw_worldui_player_skill(class_skill[it.shield_class]);x.skill_known=x.skill>=0;
        }
        if(side==AW_BW_PLAYER && it.enchant_kind!=AW_ENCH_NONE && it.charge_max>0){
            x.charge_known=1;x.charge=AW_MagicCharge(&aw_state,&it);}
        if(it.enchant_kind!=AW_ENCH_NONE && aw_worldui_enchant_lines)
            x.effects=aw_worldui_enchant_lines(&it,magic,BW_MAGIC,effect,AW_ITEMINFO_EFFECTS);
        else if((it.flags&AW_INV_ALCHEMY) && aw_worldui_alchemy_lines)aw_worldui_alchemy_lines(&it,magic,BW_MAGIC);
        else if(aw_worldui_soul_lines)aw_worldui_soul_lines(&it,magic,BW_MAGIC);
        if(x.effects>AW_ITEMINFO_EFFECTS)x.effects=AW_ITEMINFO_EFFECTS;
        x.magic=magic;
        AW_ItemInfoCompose(&it,&x,text,AW_BW_INFO_LINES*AW_BW_INFO_TEXT,left);
        AW_ItemInfoCaption(&it,b->count,o->caption,sizeof(o->caption));
        if(x.effects>0 && aw_worldui_effect_icons)
            aw_worldui_effect_icons(effect,x.effects,bw_cache->icon,bw_cache->ok);
    }else{
        left[0]=left[1]=-1;
        Q_snprintf(o->caption,sizeof(o->caption),"%s",b->name);
        Q_snprintf(text,AW_BW_INFO_LINES*AW_BW_INFO_TEXT,"Value: %d",b->value);
    }
    /* the composed text's lines; those of the enchantment's effects (LEFT[0] to LEFT[1]) left-aligned, the first
     * X.EFFECTS of them with their icons */
    for(p=text,line=0;*p && o->lines<AW_BW_INFO_LINES-1;p=*e?e+1:e){
        for(e=p;*e && *e!='\n';e++);
        at=(int)(p-text);
        Q_snprintf(o->line[o->lines],AW_BW_INFO_TEXT,"%.*s",(int)(e-p),p);
        o->icon[o->lines]=-1;
        if(left[0]>=0 && at>=left[0] && at<left[1]){o->left[o->lines]=1;if(line<x.effects)o->icon[o->lines]=(signed char)line;line++;}
        o->lines++;
    }
    if(!b->refused){   /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: a thing the merchant does not take has no price */
        Q_snprintf(o->line[o->lines],AW_BW_INFO_TEXT,"%s: %d",AW_BarterWinWord(bwin,AW_BW_W_PRICE),b->price);
        o->icon[o->lines]=-1;o->lines++;
    }
    free(text);
    return o;
}
static void bw_effect_icon(void *ctx,int icon,int x,int y){
    int r;
    (void)ctx;
    if(!bw_cache || icon<0 || icon>=AW_ITEMINFO_EFFECTS || !bw_cache->ok[icon] || x<0 || y<0 ||
       x+AW_ITEMINFO_FX_ICON>(int)vid.width || y+AW_ITEMINFO_FX_ICON>(int)vid.height){
        AW_UIFill(x,y,AW_ITEMINFO_FX_ICON,AW_ITEMINFO_FX_ICON,AW_UIColor(150,135,104));
        AW_UIFill(x+1,y+1,AW_ITEMINFO_FX_ICON-2,AW_ITEMINFO_FX_ICON-2,AW_UIColor(0,0,0));
        return;
    }
    for(r=0;r<AW_ITEMINFO_FX_ICON;r++)
        memcpy(vid.buffer+(y+r)*vid.rowbytes+x,bw_cache->icon[icon]+r*AW_ITEMINFO_FX_ICON,AW_ITEMINFO_FX_ICON);
}
static void bw_draw(void){
    aw_bw_draw_t d;int x=-1,y=-1;
    memset(&d,0,sizeof(d));
    d.title=aw_title_bar;d.item_icon=bw_item_icon;d.info=bw_info;d.effect_icon=bw_effect_icon;
    if(AW_WorldUIActive())AW_WorldUIPointer(&x,&y);
    AW_BarterWinPointer(bwin,x,y);
    AW_BarterWinDraw(bwin,&d,realtime);
}
/* BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75: an action's cost since FROM, as the open's line has it: the offer and the
 * close always, a thing put in or taken back when it took 20 ms or more */
static void bw_action_cost(const char *name,const bw_cost_t *from,int always){
    bw_cost_t to;int ms;
    bw_cost_now(&to);ms=BW_MS(to.t-from->t);
    if(always || ms>=20)
        Con_Printf("Barter: %s in %d ms (disk %d ms, actor reads %lu in %d ms, narrow loads %lu in %d ms, searches %lu)\n",
                   name,ms,BW_MS(to.disk-from->disk),to.reads-from->reads,BW_MS(to.actor_wait-from->actor_wait),
                   to.narrow-from->narrow,BW_MS(to.narrow_time-from->narrow_time),to.searches-from->searches);
}
static int bw_key(int k,int mouse_x,int mouse_y){
    aw_bw_action_t a=AW_BarterWinKey(bwin,k,mouse_x,mouse_y);bw_cost_t from;
    if(a.click)AW_SoulGemPlay(AW_SOULGEM_SOUND_CLICK);   /* "Menu Click": a tab, a button (mousemanager.cpp 178-185) */
    bw_cost_now(&from);
    switch(a.kind){
    case AW_BW_CLOSE:bw_close();bw_action_cost("close",&from,1);return 1;
    case AW_BW_TAKE:bw_take(a.side,a.index);bw_action_cost("take",&from,0);break;
    case AW_BW_RETURN:bw_return(a.side,a.index);bw_action_cost("return",&from,0);break;
    case AW_BW_OFFER:bw_offer();bw_action_cost("offer",&from,1);break;
    case AW_BW_REFUSE:bw_refuse(a.side,a.index);break;   /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75 */
    }
    return !fight_started && !travel_after && !leave_after && !share_after;
}
static void bw_dragged(int mouse_x,int mouse_y){AW_BarterWinDrag(bwin,mouse_x,mouse_y);}
/* Repair (OpenMW MerchantRepair): the player's weapons and armour below full health, by name, each at the game's
 * price for the missing points through the offer; mending sets it to full */
static void repair_open(void){
    aw_dial_person_t player,npc;int fight,flee,i,j,n;
    if(!wares && !(wares=(aw_dial_ware_t *)AW_TryMalloc(sizeof(aw_dial_ware_t)*WARE_ROWS)))return;
    if(!ware_label && !(ware_label=(char (*)[64])AW_TryMalloc(64*WARE_ROWS)))return;
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    n=AW_MwscriptRepairables(wares,ware_max,ware_now,WARE_ROWS);
    for(i=1;i<n;i++)for(j=i;j>0 && Q_strcasecmp(wares[j-1].name,wares[j].name)>0;j--){   /* by name (any case) */
        aw_dial_ware_t w=wares[j];int a=ware_max[j],b=ware_now[j];
        wares[j]=wares[j-1];ware_max[j]=ware_max[j-1];ware_now[j]=ware_now[j-1];wares[j-1]=w;ware_max[j-1]=a;ware_now[j-1]=b;
    }
    for(i=0;i<n;i++){
        ware_price[i]=AW_DialRepairPrice(&table,wares[i].value,ware_max[i],ware_now[i],&player,&npc,disposition);
        Q_snprintf(ware_label[i],64,"%s - %d%s",wares[i].name,ware_price[i],T(AW_DIAL_TEXT_GP,"gp"));
    }
    ware_count=n;mode=6;refresh();
}
static void mend(int k){
    aw_ad_pick_t *p;
    if(k<0 || k>=ware_count)return;
    p=pick_begin(AW_AD_PAGE_REPAIR,ware_label?ware_label[k]:"",ware_price[k]);   /* AUTODIAL-NO-SERVICE-ROW-STEP-76 */
    pick_piece(p,&wares[k],0);
    if(AW_MwscriptPlayerGold(0)<ware_price[k]){pick_end(p,0,"not enough gold");return;}
    /* the listed copy: the kind's plain copies or a worn copy of its own (REPAIR-WORN-COPY-NOT-LISTED-70); then the Repair
     * sound, the gold paid and the list again, as OpenMW's MerchantRepair::onRepairButtonClick (merchantrepair.cpp 157-169;
     * DIALOGUE-SERVICE-SOUNDS-SILENT-73: the repair was silent) */
    if(AW_MwscriptMendCopy(wares[k].id,wares[k].row,1)){
        if(aw_worldui_sound)(void)aw_worldui_sound("Repair");
        SERVICE_CAUSE("repair of",wares[k].id,ware_price[k]);
        AW_MwscriptPlayerGold(-ware_price[k]);paid(ware_price[k]);AW_TX_SERVICE_END();
        pick_piece(p,&wares[k],1);pick_end(p,1,NULL);repair_open();
    }else pick_end(p,0,"no copy of it to mend");
}
/* the effect EFFECT's record: its name, flags and base cost (AMGE); a fallback name when the table has none */
static int sm_effect_info(int effect,aw_mgef_t *m,char *name,int capacity){
    int ok=AW_ActorMagicEffect(effect,m);
    Q_snprintf(name,capacity,"%s",ok && m->name[0]?m->name:"Effect");
    if(!ok){memset(m,0,sizeof(*m));Q_snprintf(name,capacity,"Effect %d",effect);}
    /* EFFECT-FIXED-FLAGS-MISSING-73: the record holds only Spellmaking, Enchanting and Negative; the ranges, no magnitude,
     * no duration, skill and attribute are the original engine's fixed flags */
    m->flags|=AW_EffectFixedFlags(effect);
    return ok;
}
/* the ranges an effect allows (MGEF CastSelf 0x40, CastTouch 0x80, CastTarget 0x100); the first allowed */
static int sm_range_ok(const aw_mgef_t *m,int range){return (m->flags&(0x40u<<range))!=0 || !(m->flags&0x1C0u);}
static void sm_effects(aw_dial_effect_t *out){
    int i;aw_mgef_t m;char name[32];
    for(i=0;i<sm->effects;i++){
        const aw_spell_effect_t *e=&sm->effect[i];
        sm_effect_info(e->effect,&m,name,sizeof(name));
        out[i].base_cost=m.base_cost;out[i].flags=(int)m.flags;out[i].magnitude_min=e->magnitude_min;
        out[i].magnitude_max=e->magnitude_max;out[i].duration=e->duration;out[i].area=e->area;out[i].range=e->range;
    }
}
static const char *sm_range_word(int r){
    return r==0?T(AW_DIAL_TEXT_RANGE_SELF,"Self"):r==1?T(AW_DIAL_TEXT_RANGE_TOUCH,"Touch"):T(AW_DIAL_TEXT_RANGE_TARGET,"Target");
}
static void sm_labels(void){
    aw_dial_person_t player,npc;int fight,flee,i,cost,price;aw_dial_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m;char name[32];
    Q_snprintf(sm_label[0],64,"%s: %s_",T(AW_DIAL_TEXT_NAME,"Name"),sm->name);
    for(i=0;i<sm->effects;i++){
        const aw_spell_effect_t *x=&sm->effect[i];
        sm_effect_info(x->effect,&m,name,sizeof(name));
        Q_snprintf(sm_label[1+i],64,"%s%s %u-%u %u %u %s",i==sm_edit?"> ":"",name,x->magnitude_min,x->magnitude_max,
                   x->duration,x->area,sm_range_word(x->range));
    }
    if(sm_edit>=0 && sm_edit<sm->effects){
        const aw_spell_effect_t *x=&sm->effect[sm_edit];
        Q_snprintf(sm_label[9],64,"  %s min: %u",T(AW_DIAL_TEXT_MAGNITUDE,"Magnitude"),x->magnitude_min);
        Q_snprintf(sm_label[10],64,"  %s max: %u",T(AW_DIAL_TEXT_MAGNITUDE,"Magnitude"),x->magnitude_max);
        Q_snprintf(sm_label[11],64,"  %s: %u %s",T(AW_DIAL_TEXT_DURATION,"Duration"),x->duration,T(AW_DIAL_TEXT_SECONDS,"secs"));
        Q_snprintf(sm_label[12],64,"  %s: %u %s",T(AW_DIAL_TEXT_AREA,"Area"),x->area,T(AW_DIAL_TEXT_FEET,"ft"));
        Q_snprintf(sm_label[13],64,"  %s: %s",T(AW_DIAL_TEXT_RANGE,"Range"),sm_range_word(x->range));
    }
    sm_effects(e);
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    cost=AW_DialSpellmakingCost(&table,e,sm->effects);price=AW_DialSpellmakingPrice(&table,e,sm->effects,&player,&npc,disposition);
    Q_snprintf(sm_label[14],64,"%s (%s %d, %d%s)",T(AW_DIAL_TEXT_BUY,"Buy"),T(AW_DIAL_TEXT_POINT_COST,"Point Cost"),cost,price,
               T(AW_DIAL_TEXT_GP,"gp"));
    for(i=0;i<sm_known_count;i++){
        sm_effect_info(sm_known[i].effect,&m,name,sizeof(name));
        Q_snprintf(sm_label[16+i],64,"%s",name);
    }
}
static void spellmaking_open(void){
    if(!sm && !(sm=(aw_made_spell_t *)AW_TryCalloc(1,sizeof(aw_made_spell_t))))return;
    if(!sm_known && !(sm_known=(aw_spell_effect_t *)AW_TryMalloc(sizeof(aw_spell_effect_t)*SM_KNOWN)))return;
    if(!sm_label && !(sm_label=(char (*)[64])AW_TryMalloc(64*SM_LABELS)))return;
    sm_known_count=AW_MwscriptKnownEffects(sm_known,SM_KNOWN);
    sm_edit=sm->effects?sm->effects-1:-1;
    sm_labels();mode=7;refresh();
}
/* Left and Right on a field change it by one (choosing it: up by one); a range steps through the allowed ones */
static void sm_change(int field,int step){
    aw_spell_effect_t *x;aw_mgef_t m;char name[32];int v,i;
    if(!sm || sm_edit<0 || sm_edit>=sm->effects)return;
    x=&sm->effect[sm_edit];sm_effect_info(x->effect,&m,name,sizeof(name));
    if(field==4){
        for(i=0;i<3;i++){x->range=(unsigned char)((x->range+(step>0?1:2))%3);if(sm_range_ok(&m,x->range))break;}
    }else{
        unsigned short *p=field==0?&x->magnitude_min:field==1?&x->magnitude_max:field==2?&x->duration:&x->area;
        if((field<2 && (m.flags&AW_DIAL_MGEF_NO_MAGNITUDE)) || (field==2 && (m.flags&AW_DIAL_MGEF_NO_DURATION)))return;
        /* the limits of the original's effect editor (no game setting holds them; its sliders, as OpenMW 0.51 keeps
         * them in files/data/mygui/openmw_edit_effect.layout): magnitude 1..100, duration 1..1440, area 0..50 */
        v=(int)*p+step;if(v<(field==3?0:1))v=field==3?0:1;if(v>(field==3?50:field==2?1440:100))v=field==3?50:field==2?1440:100;
        *p=(unsigned short)v;
        if(x->magnitude_max<x->magnitude_min){if(field==0)x->magnitude_max=x->magnitude_min;else x->magnitude_min=x->magnitude_max;}
    }
    sm_labels();
}
static void sm_add(int k){
    aw_spell_effect_t *x;aw_mgef_t m;char name[32];
    if(!sm || k<0 || k>=sm_known_count || sm->effects>=AW_MADE_EFFECTS)return;
    x=&sm->effect[sm->effects];*x=sm_known[k];
    sm_effect_info(x->effect,&m,name,sizeof(name));
    /* OpenMW EditEffectDialog::newEffect (spellcreationdialog.cpp 140-143): 1, 1, 1 second, no area, whatever the effect
     * shows (EFFECT-FIXED-FLAGS-MISSING-73: with the fixed flags read, a duration of 0 would change the cost) */
    x->magnitude_min=x->magnitude_max=1;x->duration=1;x->area=0;x->range=0;
    while(x->range<2 && !sm_range_ok(&m,x->range))x->range++;
    sm_edit=sm->effects++;
    sm_labels();mode=7;refresh();
}
/* Buy (OpenMW onBuyButtonClicked): an effect, a name, a cost above 0 and the gold; then the spell is the player's */
static void sm_buy(void){
    aw_dial_person_t player,npc;int fight,flee,price;aw_dial_effect_t e[AW_MADE_EFFECTS];
    if(!sm->effects){append(T(AW_DIAL_TEXT_NEED_EFFECT,"You have to add at least one effect to a spell."),0);return;}
    if(!sm->name[0]){append(T(AW_DIAL_TEXT_NEED_NAME,"You have to name the spell before buying it."),0);return;}
    sm_effects(e);
    if(AW_DialSpellmakingCost(&table,e,sm->effects)<=0){append(T(AW_DIAL_TEXT_ZERO_COST,"You cannot buy a spell that has a zero point cost."),0);return;}
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    price=AW_DialSpellmakingPrice(&table,e,sm->effects,&player,&npc,disposition);
    if(AW_MwscriptPlayerGold(0)<price){append(T(AW_DIAL_TEXT_NO_GOLD_SPELL,"You do not have enough gold to buy this spell."),0);return;}
    if(AW_MadeSpellAdd(sm)<0){append("(No room for another made spell in this build.)",0);return;}
    SERVICE_CAUSE("spell made,",sm->name,price);
    AW_MwscriptPlayerGold(-price);paid(price);AW_TX_SERVICE_END();
    memset(sm,0,sizeof(*sm));sm_edit=-1;mode=0;refresh();
}
static int en_soul(void){return en_gem>=0?AW_GemSoul(en_gem):0;}
static int en_constant(void){return en && en->cast_type==3;}
static void en_effects(aw_dial_effect_t *out){
    int i;aw_mgef_t m;char name[32];
    for(i=0;i<en->effects;i++){
        const aw_spell_effect_t *e=&en->effect[i];
        sm_effect_info(e->effect,&m,name,sizeof(name));
        out[i].base_cost=m.base_cost;out[i].flags=(int)m.flags;out[i].magnitude_min=e->magnitude_min;
        out[i].magnitude_max=e->magnitude_max;out[i].duration=e->duration;out[i].area=e->area;out[i].range=e->range;
    }
}
static const char *en_style_word(int s){
    return s==0?T(AW_DIAL_TEXT_CAST_ONCE,"Cast Once"):s==1?T(AW_DIAL_TEXT_CAST_STRIKES,"Cast When Strikes"):
           s==2?T(AW_DIAL_TEXT_CAST_USED,"Cast When Used"):T(AW_DIAL_TEXT_CAST_CONSTANT,"Constant Effect");
}
/* a filled gem as the player reads it: the gem's name, its soul's creature and the soul's size, "Common Soul Gem (Scamp)
 * 100" (ENCHANTING-61: the record ids "misc_soulgem_common (100)" were shown, seen in play 2026-12-11) */
static int en_gem_label(int i,char *out,int size){
    char gem[40],soul[40];int creature;aw_inventory_item_t it;
    if(!AW_GemAt(i,gem,sizeof(gem),&creature))return 0;
    if(!AW_SoulGemSoulName(creature,soul,sizeof(soul)))Q_snprintf(soul,sizeof(soul),"?");
    Q_snprintf(out,size,"%.28s (%.20s) %d",AW_InventoryRead(gem,&it) && it.name[0]?it.name:gem,soul,AW_GemSoul(i));
    return 1;
}
static void en_labels(void){
    aw_dial_person_t player,npc;int fight,flee,i,cost,price,chance,capacity;aw_dial_effect_t e[AW_MADE_EFFECTS];
    aw_mgef_t m;char name[32];float points;
    Q_snprintf(en_label[0],64,"%s: %s_",T(AW_DIAL_TEXT_NAME,"Name"),en->name);
    capacity=en_item>=0?AW_DialEnchantCapacity(&table,(float)en_points[en_item]):0;
    Q_snprintf(en_label[1],64,"%s: %s (%d)",T(AW_DIAL_TEXT_ITEM,"Item"),en_item>=0?en_wares[en_item].name:"-",capacity);
    {char gem[56];
     if(en_gem>=0 && en_gem_label(en_gem,gem,sizeof(gem)))Q_snprintf(en_label[2],64,"%s: %s",T(AW_DIAL_TEXT_SOUL,"Soul"),gem);
     else Q_snprintf(en_label[2],64,"%s: -",T(AW_DIAL_TEXT_SOUL,"Soul"));}
    Q_snprintf(en_label[3],64,"%s",en_style_word(en->cast_type));
    for(i=0;i<en->effects;i++){
        const aw_spell_effect_t *x=&en->effect[i];
        sm_effect_info(x->effect,&m,name,sizeof(name));
        Q_snprintf(en_label[4+i],64,"%s%s %u-%u %u %u %s",i==en_edit?"> ":"",name,x->magnitude_min,x->magnitude_max,
                   x->duration,x->area,sm_range_word(x->range));
    }
    if(en_edit>=0 && en_edit<en->effects){
        const aw_spell_effect_t *x=&en->effect[en_edit];
        Q_snprintf(en_label[12],64,"  %s min: %u",T(AW_DIAL_TEXT_MAGNITUDE,"Magnitude"),x->magnitude_min);
        Q_snprintf(en_label[13],64,"  %s max: %u",T(AW_DIAL_TEXT_MAGNITUDE,"Magnitude"),x->magnitude_max);
        Q_snprintf(en_label[14],64,"  %s: %u %s",T(AW_DIAL_TEXT_DURATION,"Duration"),x->duration,T(AW_DIAL_TEXT_SECONDS,"secs"));
        Q_snprintf(en_label[15],64,"  %s: %u %s",T(AW_DIAL_TEXT_AREA,"Area"),x->area,T(AW_DIAL_TEXT_FEET,"ft"));
        Q_snprintf(en_label[16],64,"  %s: %s",T(AW_DIAL_TEXT_RANGE,"Range"),sm_range_word(x->range));
    }
    en_effects(e);
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    points=AW_DialEnchantPoints(&table,e,en->effects,en_constant(),0);
    cost=AW_DialEnchantCastCost(&table,e,en->effects,en_constant(),AW_MwscriptPlayerSkill(9,0));
    if(self_enchant)   /* OpenMW setPtr with a soul gem: Create, no price; the chance only with "show enchant chance" (off) */
        Q_snprintf(en_label[17],64,"%.20s (%s %d/%d, %s %d)",AW_SoulGemWord(AW_SOULGEM_WORD_CREATE),
                   T(AW_DIAL_TEXT_POINT_COST,"Point Cost"),(int)points,capacity,T(AW_DIAL_TEXT_CAST_COST,"Cast Cost"),cost);
    else{
        price=AW_DialEnchantPrice(&table,e,en->effects,en_constant(),&player,&npc,disposition);
        chance=AW_DialEnchantChance(&table,e,en->effects,en_constant(),AW_MwscriptSpeakerStat(speaker_record,speaker_reference,AWA_SKILL+9),
                                    AW_MwscriptSpeakerStat(speaker_record,speaker_reference,AWA_ATTRIBUTE+1),npc.luck,npc.fatigue);
        Q_snprintf(en_label[17],64,"%s (%s %d/%d, %s %d, %s %d, %d%s)",T(AW_DIAL_TEXT_BUY,"Buy"),T(AW_DIAL_TEXT_POINT_COST,"Point Cost"),
                   (int)points,capacity,T(AW_DIAL_TEXT_CAST_COST,"Cast Cost"),cost,T(AW_DIAL_TEXT_CHANCE,"Chance"),chance,price,
                   T(AW_DIAL_TEXT_GP,"gp"));
    }
    for(i=0;i<en_items;i++)Q_snprintf(en_label[20+i],64,"%s (%d)",en_wares[i].name,AW_DialEnchantCapacity(&table,(float)en_points[i]));
    for(i=0;i<AW_GemCount() && i<64;i++)if(!en_gem_label(i,en_label[44+i],64))en_label[44+i][0]=0;
    en_view();   /* ENCHANT-WINDOW-73: the window shows the same */
}
static void enchanting_open(void){
    if(!en && !(en=(aw_made_item_t *)AW_TryCalloc(1,sizeof(aw_made_item_t))))return;
    if(!en_wares && !(en_wares=(aw_dial_ware_t *)AW_TryMalloc(sizeof(aw_dial_ware_t)*EN_ITEMS)))return;
    if(!en_label && !(en_label=(char (*)[64])AW_TryMalloc(64*EN_LABELS)))return;
    if(!sm_known && !(sm_known=(aw_spell_effect_t *)AW_TryMalloc(sizeof(aw_spell_effect_t)*SM_KNOWN)))return;
    if(!sm_label && !(sm_label=(char (*)[64])AW_TryMalloc(64*SM_LABELS)))return;
    if(!sm && !(sm=(aw_made_spell_t *)AW_TryCalloc(1,sizeof(aw_made_spell_t))))return;
    sm_known_count=AW_MwscriptKnownEffects(sm_known,SM_KNOWN);sm_labels();   /* the effect names for page 12 */
    en_items=AW_MwscriptEnchantables(en_wares,en_points,en_kind,EN_ITEMS);
    if(en_item>=en_items)en_item=-1;
    if(en_gem>=AW_GemCount())en_gem=-1;
    ew_open();   /* ENCHANT-WINDOW-73 */
    en_labels();mode=9;refresh();
}
static void en_change(int field,int step){
    aw_spell_effect_t *x;aw_mgef_t m;char name[32];int v,i;
    if(!en || en_edit<0 || en_edit>=en->effects)return;
    x=&en->effect[en_edit];sm_effect_info(x->effect,&m,name,sizeof(name));
    if(field==4){
        if(en_constant())return;                                   /* a constant effect is on the wearer */
        for(i=0;i<3;i++){x->range=(unsigned char)((x->range+(step>0?1:2))%3);if(sm_range_ok(&m,x->range))break;}
        if(x->range==0)x->area=0;      /* on Self no area (OpenMW EditEffectDialog::onRangeButtonClicked) */
    }else if(field==5){
        /* ENCHANT-WINDOW-73: the skill (27) or the attribute (8) the effect names, one on (OpenMW picks it in its
         * SelectSkillDialog / SelectAttributeDialog before the editor; here the editor's own row) */
        if(m.flags&AW_EFFECT_FIXED_SKILL){v=(x->skill<0?0:x->skill)+(step>0?1:26);x->skill=(signed char)(v%27);}
        else if(m.flags&AW_EFFECT_FIXED_ATTRIBUTE){v=(x->attribute<0?0:x->attribute)+(step>0?1:7);x->attribute=(signed char)(v%8);}
    }else{
        unsigned short *p=field==0?&x->magnitude_min:field==1?&x->magnitude_max:field==2?&x->duration:&x->area;
        if((field<2 && (m.flags&AW_DIAL_MGEF_NO_MAGNITUDE)) || (field==2 && ((m.flags&AW_DIAL_MGEF_NO_DURATION) || en_constant())))return;
        /* the original editor's limits (as for Spellmaking) */
        v=(int)*p+step;if(v<(field==3?0:1))v=field==3?0:1;if(v>(field==3?50:field==2?1440:100))v=field==3?50:field==2?1440:100;
        *p=(unsigned short)v;
        if(x->magnitude_max<x->magnitude_min){if(field==0)x->magnitude_max=x->magnitude_min;else x->magnitude_min=x->magnitude_max;}
    }
    en_labels();
}
static void en_set_style(void){
    if(en_item<0)return;
    en->cast_type=(unsigned char)AW_DialNextCastStyle(en_kind[en_item],en->cast_type,en_soul(),&table);
    if(en_constant()){int i;for(i=0;i<en->effects;i++)en->effect[i].range=0;}
    en_labels();
}
static void en_add(int k){
    aw_spell_effect_t *x;aw_mgef_t m;char name[32];
    if(k<0 || k>=sm_known_count || en->effects>=AW_MADE_EFFECTS)return;
    x=&en->effect[en->effects];*x=sm_known[k];sm_effect_info(x->effect,&m,name,sizeof(name));
    x->magnitude_min=x->magnitude_max=1;x->duration=1;x->area=0;x->range=0;   /* as sm_add (OpenMW newEffect 140-143) */
    while(!en_constant() && x->range<2 && !sm_range_ok(&m,x->range))x->range++;
    en_edit=en->effects++;en_labels();mode=9;refresh();
}
/* ENCHANT-WINDOW-73: effect K taken off, the others kept in their order (the effect editor's Delete and the Cancel of a
 * new effect: OpenMW EffectEditorBase::onEffectRemoved) */
static void en_remove(int k){
    int i;
    if(!en || k<0 || k>=en->effects)return;
    for(i=k;i<en->effects-1;i++)en->effect[i]=en->effect[i+1];
    en->effects--;en_edit=-1;
}
/* ENCHANT-WINDOW-73: a line for the player in the Enchanting window's box (a refusal, a failed enchantment), shown for a
 * message's time (AW_MsgBoxSeconds) or until the next key; and the same line in the conversation as before */
static void ew_status(const char *s){if(ew && s)AW_EnchWinStatus(ew,s,realtime+AW_MsgBoxSeconds(s));}
static void en_say(const char *s){append(s,0);ew_status(s);}
/* ENCHANTING-61: Create on the self-enchant page (OpenMW Enchanting::create with the player as the enchanter, and
 * onBuyButtonClicked): the gem is spent whatever comes (Azura's Star stays, emptied), then the player's chance (his
 * Enchant, Intelligence and Luck and fatigue term, AW_DialEnchantChance) against a roll 0..99. Made: the item, the
 * Enchant skill's create use (2), "enchant success", sEnchantmentMenu12 and the page closes. Failed: "enchant fail",
 * sNotifyMessage34, the item kept, the page stays with the next gem of that kind and soul (else none, the cast style
 * stepped again as OpenMW does when the gem goes) */
static void en_self_create(const aw_dial_effect_t *e){
    aw_dial_person_t player,npc;int fight,flee,chance,roll,creature;float enchant,intelligence,luck;char gem[40];
    AW_MwscriptPersons("",0,&player,&npc,&fight,&flee);
    AW_SoulGemPlayerStats(&enchant,&intelligence,&luck);
    chance=AW_DialEnchantChance(&table,e,en->effects,en_constant(),enchant,intelligence,luck,player.fatigue);
    roll=AW_Roll(100);
    Con_DPrintf("Enchanting: self, chance %d, roll %d: %s\n",chance,roll,AW_SoulGemSelfSucceeds(chance,roll)?"made":"failed");
    if(AW_SoulGemSelfSucceeds(chance,roll)){
        Q_snprintf(en->base,sizeof(en->base),"%s",en_wares[en_item].id);
        en->charge=en->charge_max=en_constant()?0:(float)en_soul();
        if(!AW_MwscriptEnchant(en,en_gem)){en_say("(No room for another enchanted item in this build.)");return;}
        AW_LevelupUse(9,2,1);
        AW_SoulGemPlay(AW_SOULGEM_SOUND_SUCCESS);
        AW_MsgBoxShow(AW_SoulGemWord(AW_SOULGEM_WORD_DONE),NULL,0);
        leave_after=1;return;
    }
    if(!AW_GemAt(en_gem,gem,sizeof(gem),&creature))return;
    AW_TX_CAUSE(("self-enchanting failed (roll %d, chance %d)",roll,chance));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    AW_SoulGemSpend(en_gem);
    AW_TX_CAUSE_END();
    AW_SoulGemPlay(AW_SOULGEM_SOUND_FAIL);
    append(AW_SoulGemWord(AW_SOULGEM_WORD_FAILED),0);
    ew_status(AW_SoulGemWord(AW_SOULGEM_WORD_FAILED));   /* ENCHANT-WINDOW-73: the window covers the conversation */
    if((en_gem=AW_SoulGemEntry(gem,creature))<0 && en_item>=0)
        en->cast_type=(unsigned char)AW_DialNextCastStyle(en_kind[en_item],en->cast_type,0,&table);
    en_labels();refresh();
}
/* Buy (OpenMW onBuyButtonClicked): an effect, a name, a soul, an item, the points within the item, the gold; at an
 * enchanter it always succeeds (OpenMW Enchanting::create: only self-enchanting rolls the chance) */
static void en_buy(void){
    aw_dial_person_t player,npc;int fight,flee,price;aw_dial_effect_t e[AW_MADE_EFFECTS];
    /* the refusals go to the conversation and, while the Enchanting window covers it, to the window's box too */
    if(!en->effects){en_say(T(AW_DIAL_TEXT_NEED_ENCH_EFFECT,"You must add at least one effect to an enchantment"));return;}
    if(!en->name[0]){en_say(T(AW_DIAL_TEXT_NEED_NAME,"You have to name the spell before buying it."));return;}
    if(en_gem<0){en_say(T(AW_DIAL_TEXT_NEED_SOUL,"You must have a soul gem with a soul to make an Enchanted Item"));return;}
    if(en_item<0){en_say(T(AW_DIAL_TEXT_NEED_ITEM,"You have to have an item to enchant."));return;}
    en_effects(e);
    if((int)AW_DialEnchantPoints(&table,e,en->effects,en_constant(),0)>AW_DialEnchantCapacity(&table,(float)en_points[en_item])){
        en_say(T(AW_DIAL_TEXT_TOO_MUCH,"You cannot add more enchantment to an object than it can hold."));return;}
    if(self_enchant){en_self_create(e);return;}
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    price=AW_DialEnchantPrice(&table,e,en->effects,en_constant(),&player,&npc,disposition);
    if(AW_MwscriptPlayerGold(0)<price){en_say(T(AW_DIAL_TEXT_NO_GOLD_SPELL,"You do not have enough gold."));return;}
    Q_snprintf(en->base,sizeof(en->base),"%s",en_wares[en_item].id);
    en->charge=en->charge_max=en_constant()?0:(float)en_soul();
    /* DBG-GOLD-TRANSACTION-LOG-75: one deal for the item and the gem given, the gold paid and the made item received */
    SERVICE_CAUSE("enchantment,",en->name,price);
    if(!AW_MwscriptEnchant(en,en_gem)){AW_TX_SERVICE_END();en_say("(No room for another enchanted item in this build.)");return;}
    AW_MwscriptPlayerGold(-price);paid(price);AW_TX_SERVICE_END();
    AW_SoulGemPlay(AW_SOULGEM_SOUND_SUCCESS);   /* "enchant success" (OpenMW onBuyButtonClicked; ENCHANTING-61) */
    append(T(AW_DIAL_TEXT_ENCHANT_DONE,"You have successfully created an enchanted item"),0);
    memset(en,0,sizeof(*en));en_item=en_gem=en_edit=-1;mode=0;refresh();
}
/* ---- ENCHANT-WINDOW-73: the Enchanting window over page 9 (aw_enchwin.h, docs/ENCHANTING_WINDOW.md) ----
 * The view is filled from the page's own state (en, en_item, en_gem, en_edit) every time the page's labels are made
 * (en_labels), and what the player does in the window is carried out by the page's own functions (en_add, en_change,
 * en_set_style, en_buy). The pictures: the items' from the inventory window's own picture slots (aw_icons.c
 * inventory_row_icon), the effects' small and large icons and descriptions from gfx/effects.awe (aw_fxrow.c), read once
 * and kept while the window is open. */
#define EW_ALLOW_ENCHANTING 0x400u      /* MGEF AllowEnchanting (components/esm3/loadmgef.hpp) */
#define EW_ITEM_KINDS 8
static const char *const ew_item_kind[EW_ITEM_KINDS]={"Item","Weapon","Armor","Clothing","Potion","Ingredient","Book","Misc"};
static const signed char ew_school_skill[6]={11,13,10,12,14,15};   /* the schools' skills: Alteration .. Restoration */
static int ew_row_ref[AW_EW_ROWS];      /* a picker row's thing: en_wares index, filled-gem entry or sm_known index */
static int ew_new;                      /* the effect in the editor was added there (Cancel takes it off again) */
static aw_spell_effect_t ew_saved;      /* the edited effect as it was (Cancel puts it back: OpenMW EditEffectDialog::exit) */
struct ew_pics_s {
    unsigned char fx[AW_FX_EFFECTS][AW_FX_HUD_ICON*AW_FX_HUD_ICON],fx_state[AW_FX_EFFECTS];   /* 1 read, 2 none */
    short big_effect;int big_state;unsigned char big[AW_FX_LIST_ICON*AW_FX_LIST_ICON];char desc[640];
};
static int ew_on(void){return ew && ew_view && en && mode==9;}
static const char *ew_skill(int i){return i>=0 && i<27?T(AW_DIAL_TEXT_SKILL0+i,skill_names[i]):"";}
static const char *ew_school(int school){return school>=0 && school<6?ew_skill(ew_school_skill[school]):"";}
static void ew_open(void){
    if(!ew && !(ew=(aw_enchwin_t *)AW_TryCalloc(1,sizeof(aw_enchwin_t))))return;
    if(!ew_view && !(ew_view=(aw_ew_view_t *)AW_TryCalloc(1,sizeof(aw_ew_view_t)))){free(ew);ew=NULL;return;}
    /* no pictures without their memory: the window draws empty frames in their places */
    if(!ew_pics && (ew_pics=(struct ew_pics_s *)AW_TryCalloc(1,sizeof(struct ew_pics_s)))!=NULL)ew_pics->big_effect=-1;
    memset(ew_view,0,sizeof(*ew_view));ew_new=0;
    AW_EnchWinOpen(ew,ew_view);
}
/* the small icons of EFFECTS not read yet, eight to an open of the effect file */
static void ew_fx_want(const short *effects,int n){
    short e[8];unsigned char ok[8],px[8][AW_FX_HUD_ICON*AW_FX_HUD_ICON];int i,j,k=0,x;
    if(!ew_pics)return;
    for(i=0;i<=n;i++){
        if(i<n){
            x=effects[i];
            if(x<0 || x>=AW_FX_EFFECTS || ew_pics->fx_state[x])continue;
            for(j=0;j<k && e[j]!=x;j++);
            if(j<k)continue;
            e[k++]=(short)x;
        }
        if(k==8 || (i==n && k)){
            memset(ok,0,sizeof(ok));
            AW_FxSmallIcons(e,k,px,ok);
            for(j=0;j<k;j++){
                if(ok[j])memcpy(ew_pics->fx[e[j]],px[j],sizeof(px[j]));
                ew_pics->fx_state[e[j]]=(unsigned char)(ok[j]?1:2);
            }
            k=0;
        }
    }
}
/* the large icon and the description of EFFECT, read when it changes */
static void ew_big(int effect){
    if(ew_pics->big_effect==effect)return;
    ew_pics->big_effect=(short)effect;ew_pics->desc[0]=0;
    ew_pics->big_state=AW_FxEffectInfo(effect,ew_pics->big,ew_pics->desc,(int)sizeof(ew_pics->desc));
}
static void ew_blit(const unsigned char *px,int size,int x,int y){
    int r;
    if(x<0 || y<0 || x+size>(int)vid.width || y+size>(int)vid.height)return;
    for(r=0;r<size;r++)memcpy(vid.buffer+(y+r)*vid.rowbytes+x,px+r*size,(size_t)size);
}
static void ew_empty(int size,int x,int y){   /* a picture that is not there: an empty framed place */
    AW_UIFill(x,y,size,size,AW_UIColor(150,135,104));AW_UIFill(x+1,y+1,size-2,size-2,AW_UIColor(0,0,0));
}
static void ew_item_icon(void *ctx,int slot,const char *id,int x,int y){
    (void)ctx;
    if(!id || !id[0] || !aw_inventory_row_icon || !aw_inventory_row_icon(slot,id,0,x,y))ew_empty(16,x,y);
}
static void ew_effect_icon(void *ctx,int effect,int large,int x,int y){
    int size=large?AW_FX_LIST_ICON:AW_FX_HUD_ICON;
    (void)ctx;
    if(!ew_pics || effect<0 || effect>=AW_FX_EFFECTS){ew_empty(size,x,y);return;}
    if(large){
        ew_big(effect);
        if(ew_pics->big_state&1)ew_blit(ew_pics->big,size,x,y);else ew_empty(size,x,y);
        return;
    }
    if(!ew_pics->fx_state[effect]){short e=(short)effect;ew_fx_want(&e,1);}
    if(ew_pics->fx_state[effect]==1)ew_blit(ew_pics->fx[effect],size,x,y);else ew_empty(size,x,y);
}
static const char *ew_describe(void *ctx,int effect){
    (void)ctx;
    if(!ew_pics || effect<0 || effect>=AW_FX_EFFECTS)return NULL;
    ew_big(effect);
    return (ew_pics->big_state&2) && ew_pics->desc[0]?ew_pics->desc:NULL;
}
/* an effect of the item as the spell list words it (OpenMW MWSpellEffect): its record's flags with the fixed ones, the
 * skill or attribute it names */
static void ew_line(const aw_spell_effect_t *x,const aw_mgef_t *m,const char *name,aw_sl_effect_t *s){
    memset(s,0,sizeof(*s));
    s->effect=x->effect;s->range=x->range;s->area=x->area;s->duration=x->duration;
    s->min=x->magnitude_min;s->max=x->magnitude_max;s->flags=m->flags;
    Q_snprintf(s->name,sizeof(s->name),"%s",name);
    if((m->flags&AW_EFFECT_FIXED_ATTRIBUTE) && x->attribute>=0)Q_snprintf(s->arg,sizeof(s->arg),"%s",AW_StatsAttributeName(x->attribute));
    else if((m->flags&AW_EFFECT_FIXED_SKILL) && x->skill>=0)Q_snprintf(s->arg,sizeof(s->arg),"%s",ew_skill(x->skill));
}
static void ew_field(aw_ew_custom_t *c,int f,int value,int low,int high,const char *unit,int percent){
    c->shown[f]=1;c->value[f]=value;c->low[f]=low;c->high[f]=high>low?high:low;
    if(percent)Q_snprintf(c->text[f],sizeof(c->text[f]),"%d%%",value);
    else if(unit && unit[0])Q_snprintf(c->text[f],sizeof(c->text[f]),"%d %s",value,unit);
    else Q_snprintf(c->text[f],sizeof(c->text[f]),"%d",value);
}
/* the effect editor's rows (OpenMW EditEffectDialog: setMagicEffect and updateBoxes): Range always, its choices the
 * ranges the effect allows (Self only on a constant effect); the skill or attribute it names; Magnitude unless it has
 * none (the Max never below the Min: onMagnitudeMaxChanged); Duration unless it has none or the effect is constant;
 * Area unless the range is Self. The limits of the original's sliders (as en_change). */
static void ew_custom(const float *costs){
    aw_ew_custom_t *c=&ew_view->custom;const aw_spell_effect_t *x;aw_mgef_t m;char name[32];int r,kind,constant=en_constant();
    memset(c,0,sizeof(*c));c->effect=-1;
    if(en_edit<0 || en_edit>=en->effects)return;
    x=&en->effect[en_edit];sm_effect_info(x->effect,&m,name,sizeof(name));
    c->effect=x->effect;c->editing=!ew_new;c->cost=(int)costs[en_edit];
    Q_snprintf(c->name,sizeof(c->name),"%s",name);Q_snprintf(c->school,sizeof(c->school),"%s",ew_school(m.school));
    c->shown[AW_EW_F_RANGE]=1;
    for(r=0;r<3;r++)if(constant?r==0:sm_range_ok(&m,r))c->steps[AW_EW_F_RANGE]++;
    c->value[AW_EW_F_RANGE]=x->range;Q_snprintf(c->text[AW_EW_F_RANGE],sizeof(c->text[0]),"%s",sm_range_word(x->range));
    if(m.flags&(AW_EFFECT_FIXED_SKILL|AW_EFFECT_FIXED_ATTRIBUTE)){
        c->arg_is_skill=(m.flags&AW_EFFECT_FIXED_SKILL)!=0;
        c->shown[AW_EW_F_ARG]=1;c->steps[AW_EW_F_ARG]=c->arg_is_skill?27:8;
        c->value[AW_EW_F_ARG]=c->arg_is_skill?x->skill:x->attribute;
        Q_snprintf(c->text[AW_EW_F_ARG],sizeof(c->text[0]),"%s",c->arg_is_skill?ew_skill(x->skill):AW_StatsAttributeName(x->attribute));
    }
    if(!(m.flags&AW_DIAL_MGEF_NO_MAGNITUDE)){
        const char *unit;
        kind=AW_SpellMagnitudeKind(x->effect,m.flags);
        unit=kind==AW_SL_MAG_POINTS?T(AW_DIAL_TEXT_POINTS,"pts"):kind==AW_SL_MAG_FEET?T(AW_DIAL_TEXT_FEET,"ft"):"";
        ew_field(c,AW_EW_F_MIN,x->magnitude_min,1,100,unit,kind==AW_SL_MAG_PERCENT);
        ew_field(c,AW_EW_F_MAX,x->magnitude_max,x->magnitude_min,100,unit,kind==AW_SL_MAG_PERCENT);
    }
    if(!(m.flags&AW_DIAL_MGEF_NO_DURATION) && !constant)
        ew_field(c,AW_EW_F_DURATION,x->duration,1,1440,T(AW_DIAL_TEXT_SECONDS,"secs"),0);
    if(x->range!=0)ew_field(c,AW_EW_F_AREA,x->area,0,50,T(AW_DIAL_TEXT_FEET,"ft"),0);
}
/* how many cast types the item takes in turn (OpenMW Enchanting::nextCastStyle from the one set) */
static int ew_styles(void){
    int s=en->cast_type,n=1,i;
    if(en_item<0)return 1;
    for(i=0;i<4;i++){s=AW_DialNextCastStyle(en_kind[en_item],s,en_soul(),&table);if(s==en->cast_type)break;n++;}
    return n;
}
/* the window's words: the game's where the table or the enchant settings have them, else the window's own */
static void ew_words(void){
    const char **w=ew_view->word;
    w[AW_EW_W_TITLE]=T(AW_DIAL_TEXT_ENCHANTING,NULL);w[AW_EW_W_ITEMS]=AW_SoulGemWord(AW_SOULGEM_WORD_SELECT_ITEM);
    w[AW_EW_W_SOULS]=AW_SoulGemWord(AW_SOULGEM_WORD_WITH_SOULS);w[AW_EW_W_PICK_EFFECT]=AW_SoulGemWord(AW_SOULGEM_WORD_MAGIC_EFFECTS);
    w[AW_EW_W_NAME]=T(AW_DIAL_TEXT_NAME,NULL);w[AW_EW_W_ITEM]=T(AW_DIAL_TEXT_ITEM,NULL);w[AW_EW_W_SOUL]=T(AW_DIAL_TEXT_SOUL,NULL);
    w[AW_EW_W_EFFECTS]=T(AW_DIAL_TEXT_EFFECTS,NULL);w[AW_EW_W_CAST_COST]=T(AW_DIAL_TEXT_CAST_COST,NULL);
    w[AW_EW_W_CHANCE]=T(AW_DIAL_TEXT_CHANCE,NULL);w[AW_EW_W_BUY]=T(AW_DIAL_TEXT_BUY,NULL);
    w[AW_EW_W_CREATE]=AW_SoulGemWord(AW_SOULGEM_WORD_CREATE);w[AW_EW_W_CANCEL]=AW_SoulGemWord(AW_SOULGEM_WORD_CANCEL);
    w[AW_EW_W_OK]=AW_SoulGemWord(AW_SOULGEM_WORD_OK);w[AW_EW_W_DELETE]=AW_SoulGemWord(AW_SOULGEM_WORD_DELETE);
    w[AW_EW_W_RANGE]=T(AW_DIAL_TEXT_RANGE,NULL);w[AW_EW_W_DURATION]=T(AW_DIAL_TEXT_DURATION,NULL);
    w[AW_EW_W_AREA]=T(AW_DIAL_TEXT_AREA,NULL);
}
static void en_view(void){
    aw_ew_view_t *v=ew_view;aw_dial_effect_t e[AW_MADE_EFFECTS];float costs[AW_MADE_EFFECTS];aw_dial_person_t player,npc;
    int fight,flee,i,constant,group;aw_mgef_t m;char name[32];short fx[AW_MADE_EFFECTS];
    if(!v || !en)return;
    constant=en_constant();
    v->service=!self_enchant;
    Q_snprintf(v->name,sizeof(v->name),"%s",en->name);
    v->item_id[0]=v->item_name[0]=0;v->capacity=0;
    if(en_item>=0 && en_item<en_items){
        Q_snprintf(v->item_id,sizeof(v->item_id),"%s",en_wares[en_item].id);
        Q_snprintf(v->item_name,sizeof(v->item_name),"%s",en_wares[en_item].name);
        v->capacity=AW_DialEnchantCapacity(&table,(float)en_points[en_item]);
    }
    if(en_gem<0 || !AW_GemAt(en_gem,v->gem_id,sizeof(v->gem_id),&group) || !en_gem_label(en_gem,v->gem_label,sizeof(v->gem_label)))
        v->gem_id[0]=v->gem_label[0]=0;
    Q_snprintf(v->cast,sizeof(v->cast),"%s",en_style_word(en->cast_type));
    v->cast_steps=ew_styles();
    /* the figures as OpenMW EnchantingDialog::updateLabels: the points used (whole) and the capacity, the cast cost, the
     * gem's soul (its charge); at an enchanter the price and the player's gold; the chance never (OpenMW shows it only
     * with its "show enchant chance" setting, off by default; the original none) */
    en_effects(e);
    memset(costs,0,sizeof(costs));
    AW_DialEnchantCosts(&table,e,en->effects,constant,costs);
    v->used=(int)AW_DialEnchantPoints(&table,e,en->effects,constant,0);
    v->cast_cost=AW_DialEnchantCastCost(&table,e,en->effects,constant,AW_MwscriptPlayerSkill(9,0));
    v->charge=en_soul();v->chance=-1;v->price=v->gold=0;
    if(!self_enchant){
        AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
        v->price=AW_DialEnchantPrice(&table,e,en->effects,constant,&player,&npc,disposition);
        v->gold=AW_MwscriptPlayerGold(0);
    }
    /* each effect: its icon, its line, and what it adds to the points used (the whole part of the running cost at that
     * effect, as AW_DialEnchantPoints adds them: the column sums to the Enchantment figure) */
    v->effects=en->effects<AW_EW_MOST_EFFECTS?en->effects:AW_EW_MOST_EFFECTS;
    for(i=0;i<v->effects;i++){
        const aw_spell_effect_t *x=&en->effect[i];aw_ew_effect_t *o=&v->effect[i];aw_sl_effect_t s;
        sm_effect_info(x->effect,&m,name,sizeof(name));
        ew_line(x,&m,name,&s);
        AW_SpellEffectText(&s,constant,o->line,(int)sizeof(o->line));
        o->effect=x->effect;Q_snprintf(o->name,sizeof(o->name),"%s",name);
        o->cost=(int)costs[i];fx[i]=x->effect;
    }
    ew_fx_want(fx,v->effects);
    ew_custom(costs);
    ew_words();
    if(ew)AW_EnchWinRefresh(ew);
}
/* a picker's rows: the things that take an enchantment (Name, Type, Enchant Pts, Count); the filled gems, one row for
 * each gem and soul (the inventory's stack; the copies in the name); the effects the player knows from his spells that
 * may go on an item (OpenMW EffectEditorBase::startEditing: AllowEnchanting, each effect once; the window sorts by name) */
static void ew_rows(int screen){
    aw_ew_view_t *v=ew_view;int i,j,n=0;aw_mgef_t m;char name[32];short fx[AW_EW_ROWS];
    if(!v)return;
    if(screen==AW_EW_ITEMS){
        for(i=0;i<en_items && n<AW_EW_ROWS;i++){
            aw_ew_row_t *r=&v->row[n];int kind=en_wares[i].category;
            memset(r,0,sizeof(*r));r->effect=-1;
            Q_snprintf(r->id,sizeof(r->id),"%s",en_wares[i].id);Q_snprintf(r->name,sizeof(r->name),"%s",en_wares[i].name);
            Q_snprintf(r->text,sizeof(r->text),"%s",kind>=0 && kind<EW_ITEM_KINDS?ew_item_kind[kind]:"");
            Q_snprintf(r->mid,sizeof(r->mid),"%d",AW_DialEnchantCapacity(&table,(float)en_points[i]));
            Q_snprintf(r->right,sizeof(r->right),"%d",en_wares[i].count);
            ew_row_ref[n++]=i;
        }
    }else if(screen==AW_EW_SOULS){
        char gem[40],other[40],soul[40];int creature,c2,copies;aw_inventory_item_t it;
        for(i=0;i<AW_GemCount() && n<AW_EW_ROWS;i++){
            aw_ew_row_t *r=&v->row[n];
            if(!AW_GemAt(i,gem,sizeof(gem),&creature))continue;
            for(j=0;j<i;j++)if(AW_GemAt(j,other,sizeof(other),&c2) && c2==creature && !Q_strcasecmp(other,gem))break;
            if(j<i)continue;
            for(copies=1,j=i+1;j<AW_GemCount();j++)if(AW_GemAt(j,other,sizeof(other),&c2) && c2==creature && !Q_strcasecmp(other,gem))copies++;
            if(!AW_SoulGemSoulName(creature,soul,sizeof(soul)))Q_snprintf(soul,sizeof(soul),"?");
            memset(r,0,sizeof(*r));r->effect=-1;
            Q_snprintf(r->id,sizeof(r->id),"%s",gem);
            if(copies>1)Q_snprintf(r->name,sizeof(r->name),"%.40s (%d)",AW_InventoryRead(gem,&it) && it.name[0]?it.name:gem,copies);
            else Q_snprintf(r->name,sizeof(r->name),"%s",AW_InventoryRead(gem,&it) && it.name[0]?it.name:gem);
            Q_snprintf(r->text,sizeof(r->text),"%s",soul);
            Q_snprintf(r->right,sizeof(r->right),"%d",AW_GemSoul(i));
            ew_row_ref[n++]=i;
        }
    }else if(screen==AW_EW_EFFECTS){
        for(i=0;i<sm_known_count && n<AW_EW_ROWS;i++){
            aw_ew_row_t *r=&v->row[n];int ok=sm_effect_info(sm_known[i].effect,&m,name,sizeof(name)),c;
            if(ok && !(m.flags&EW_ALLOW_ENCHANTING))continue;   /* (no effect table: every known effect is offered) */
            for(j=0;j<n && v->row[j].effect!=sm_known[i].effect;j++);
            if(j<n)continue;
            memset(r,0,sizeof(*r));r->effect=sm_known[i].effect;
            Q_snprintf(r->name,sizeof(r->name),"%s",name);
            Q_snprintf(r->text,sizeof(r->text),"%s",ew_school(m.school));
            c=(int)(m.base_cost*100+0.5f);
            if(c%100==0)Q_snprintf(r->right,sizeof(r->right),"%d",c/100);
            else if(c%10==0)Q_snprintf(r->right,sizeof(r->right),"%d.%d",c/100,c%100/10);
            else Q_snprintf(r->right,sizeof(r->right),"%d.%02d",c/100,c%100);
            fx[n]=r->effect;ew_row_ref[n++]=i;
        }
        ew_fx_want(fx,n);
    }
    v->rows=n;
}
/* Magic Effects' row ROW chosen (OpenMW EffectEditorBase::onAvailableEffectClicked): eight effects at most
 * (sNotifyMessage28), an effect that allows no range here passed over (OpenMW returns without a word), the same effect
 * twice only when it names a skill or an attribute (sOnetypeEffectMessage); then the new effect (en_add: 1, 1, 1 second,
 * no area, the first range it allows) in the editor, the skill or attribute it names the first until chosen there */
static void ew_add(int pick){
    aw_mgef_t m;char name[32];int k,i,effect;
    if(pick<0 || pick>=ew_view->rows)return;
    k=ew_row_ref[pick];
    if(k<0 || k>=sm_known_count)return;
    effect=sm_known[k].effect;
    if(en->effects>=AW_MADE_EFFECTS){ew_status(AW_SoulGemWord(AW_SOULGEM_WORD_TOO_MANY));return;}
    sm_effect_info(effect,&m,name,sizeof(name));
    if(!en_constant() && !sm_range_ok(&m,0) && !sm_range_ok(&m,1) && !sm_range_ok(&m,2))return;
    if(!(m.flags&(AW_EFFECT_FIXED_SKILL|AW_EFFECT_FIXED_ATTRIBUTE)))
        for(i=0;i<en->effects;i++)if(en->effect[i].effect==effect){ew_status(AW_SoulGemWord(AW_SOULGEM_WORD_ONE_TYPE));return;}
    ew_new=1;
    en_add(k);
    if(en_edit>=0 && en_edit<en->effects){
        aw_spell_effect_t *x=&en->effect[en_edit];
        if((m.flags&AW_EFFECT_FIXED_SKILL) && x->skill<0)x->skill=0;
        if((m.flags&AW_EFFECT_FIXED_ATTRIBUTE) && x->attribute<0)x->attribute=0;
        en_labels();
    }
    AW_EnchWinShow(ew,AW_EW_CUSTOM);
}
/* what the player did in the window, carried out by the page's own logic; the window's keys' result */
static int ew_act(aw_ew_action_t a){
    static const signed char field_of[AW_EW_FIELDS]={4,5,0,1,2,3};   /* AW_EW_F_* -> en_change's field */
    int k;
    if(a.click)AW_SoulGemPlay(AW_SOULGEM_SOUND_CLICK);   /* "Menu Click", as the game's windows */
    switch(a.kind){
    case AW_EW_CLOSE:
        if(self_enchant)return 0;          /* from a filled gem: the window closes (Back on the page did the same) */
        mode=0;refresh();return 1;         /* at an enchanter: back to the conversation */
    case AW_EW_OPEN_ITEMS:ew_rows(AW_EW_ITEMS);AW_EnchWinShow(ew,AW_EW_ITEMS);break;
    case AW_EW_OPEN_SOULS:ew_rows(AW_EW_SOULS);AW_EnchWinShow(ew,AW_EW_SOULS);break;
    case AW_EW_OPEN_EFFECTS:ew_rows(AW_EW_EFFECTS);AW_EnchWinShow(ew,AW_EW_EFFECTS);break;
    case AW_EW_PICK_ITEM:   /* as page 10: the item, its first cast type; a constant one puts every effect on Self */
        if(a.index<0 || a.index>=ew_view->rows)break;
        en_item=ew_row_ref[a.index];
        en->cast_type=(unsigned char)AW_DialNextCastStyle(en_kind[en_item],3,en_soul(),&table);
        if(en_constant())for(k=0;k<en->effects;k++)en->effect[k].range=0;   /* OpenMW setConstantEffect */
        en_labels();AW_EnchWinShow(ew,AW_EW_MAIN);break;
    case AW_EW_PICK_SOUL:
        if(a.index<0 || a.index>=ew_view->rows)break;
        en_gem=ew_row_ref[a.index];en_labels();AW_EnchWinShow(ew,AW_EW_MAIN);break;
    case AW_EW_ADD_EFFECT:ew_add(a.index);break;
    case AW_EW_EDIT:
        if(a.index<0 || a.index>=en->effects)break;
        en_edit=a.index;ew_saved=en->effect[en_edit];ew_new=0;en_labels();AW_EnchWinShow(ew,AW_EW_CUSTOM);break;
    case AW_EW_SET:{
        aw_spell_effect_t *x;int now;
        if(en_edit<0 || en_edit>=en->effects || a.field<AW_EW_F_MIN || a.field>=AW_EW_FIELDS)break;
        x=&en->effect[en_edit];
        now=a.field==AW_EW_F_MIN?x->magnitude_min:a.field==AW_EW_F_MAX?x->magnitude_max:
            a.field==AW_EW_F_DURATION?x->duration:x->area;
        if(a.value!=now)en_change(field_of[a.field],a.value-now);
        break;}
    case AW_EW_STEP:
        if(a.field==AW_EW_F_RANGE || a.field==AW_EW_F_ARG)en_change(field_of[a.field],a.value);
        break;
    case AW_EW_OK:en_labels();AW_EnchWinShow(ew,AW_EW_MAIN);ew_new=0;break;
    case AW_EW_CANCEL:      /* OpenMW EditEffectDialog::exit: a new effect goes again, an edited one is put back */
        if(en_edit>=0 && en_edit<en->effects){if(ew_new)en_remove(en_edit);else en->effect[en_edit]=ew_saved;}
        en_labels();AW_EnchWinShow(ew,AW_EW_MAIN);ew_new=0;break;
    case AW_EW_DELETE:
        if(en_edit>=0 && en_edit<en->effects)en_remove(en_edit);
        en_labels();AW_EnchWinShow(ew,AW_EW_MAIN);ew_new=0;break;
    case AW_EW_STYLE:en_set_style();break;
    case AW_EW_CREATE:en_buy();break;
    case AW_EW_NAME:{   /* typing names the enchanted item (as on the page) */
        size_t n=strlen(en->name);
        if(a.value<0){if(n)en->name[n-1]=0;}
        else if(n<sizeof(en->name)-1 && a.value>=32 && a.value<127){en->name[n]=(char)a.value;en->name[n+1]=0;}
        en_labels();break;}
    }
    return !fight_started && !travel_after && !leave_after && !share_after;
}
static int ew_key(int k,int mouse_x,int mouse_y){return ew_act(AW_EnchWinKey(ew,k,mouse_x,mouse_y));}
static void ew_dragged(int mouse_x,int mouse_y){ew_act(AW_EnchWinDrag(ew,mouse_x,mouse_y));}
static void ew_draw(void){
    aw_ew_draw_t d;int x=-1,y=-1;
    memset(&d,0,sizeof(d));
    d.title=aw_title_bar;d.item_icon=ew_item_icon;d.effect_icon=ew_effect_icon;d.describe=ew_describe;
    if(AW_WorldUIActive())AW_WorldUIPointer(&x,&y);
    AW_EnchWinPointer(ew,x,y);
    AW_EnchWinDraw(ew,&d,realtime);
}
/* Spells (OpenMW SpellBuyingWindow): the speaker's plain spells the player does not know, by name, each at
 * max(1, cost x fSpellValueMult) through the barter offer; what the player cannot pay is greyed out */
static void spells_open(void){
    aw_dial_person_t player,npc;int fight,flee,i;
    AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);
    sale_count=AW_MwscriptSpellsForSale(speaker_record,speaker_reference,sale_spell,SPELL_ROWS,sale_name,sale_cost);
    for(i=0;i<sale_count;i++){
        sale_price[i]=AW_DialSpellPrice(&table,sale_cost[i],&player,&npc,disposition);
        Q_snprintf(sale_label[i],sizeof(sale_label[i]),"%s - %d%s",sale_name[i],sale_price[i],T(AW_DIAL_TEXT_GP,"gp"));
    }
    mode=3;refresh();
}
/* buying: the gold, the spell added to the player (a full list of spell changes refuses), the page made again.
 * DIALOGUE-SERVICE-SOUNDS-SILENT-73 (SFX-ALL-MAPPED-73): a spell bought sounds as the original's, "Item Gold Up" once
 * the spell is the player's and the gold has gone (OpenMW 0.53 apps/openmw/mwgui/spellbuyingwindow.cpp
 * onSpellButtonClick 188-197), through the windows' sound player (aw_worldui_sound); a refusal stays silent */
static void buy_spell(int k){
    aw_ad_pick_t *p=pick_begin(AW_AD_PAGE_SPELLS,sale_label[k],sale_price[k]);   /* AUTODIAL-NO-SERVICE-ROW-STEP-76 */
    pick_spell(p,sale_spell[k],0);
    if(AW_MwscriptPlayerGold(0)<sale_price[k]){pick_end(p,0,"not enough gold");return;}
    if(!AW_MwscriptBuySpell(sale_spell[k])){
        append("(No room for another spell in this build.)",0);pick_end(p,0,"no room for another spell in this build");return;}
    SERVICE_CAUSE("spell bought,",sale_name[k],sale_price[k]);
    AW_MwscriptPlayerGold(-sale_price[k]);paid(sale_price[k]);AW_TX_SERVICE_END();
    if(aw_worldui_sound!=NULL)(void)aw_worldui_sound("Item Gold Up");   /* a spell bought: spellbuyingwindow.cpp 197 */
    pick_spell(p,sale_spell[k],1);pick_end(p,1,NULL);
    spells_open();
}
/* one session: the gold, the NPC must know the skill better, the skill not past its governing attribute; then the skill
 * goes up by one, two hours pass and the conversation ends (OpenMW onTrainingSelected, onTrainingFinished).
 * MAGIC-STAT-EFFECTS-IN-RULES-72 (trainingwindow.cpp 172-191): the player's BASE skill against the trainer's (modified)
 * skill and against the governing attribute's MODIFIED value, so a Fortify Intelligence lets Alchemy be trained past
 * the base Intelligence and a Fortify Alchemy no longer blocks it; before, the skill counted its Fortify and the
 * attribute did not */
static void train(int k){
    int which=train_skill[k],base=AW_MwscriptPlayerSkillBase(which),attribute;
    aw_ad_pick_t *p=pick_begin(AW_AD_PAGE_TRAINING,train_label[k],train_price[k]);   /* AUTODIAL-NO-SERVICE-ROW-STEP-76 */
    p->skill_before=p->skill_after=base;
    if(AW_MwscriptPlayerGold(0)<train_price[k]){pick_end(p,0,"not enough gold");return;}
    if(train_npc[which]<=(float)base){
        append(T(AW_DIAL_TEXT_TRAINING_WORDS,"I cannot teach you any more of that."),0);
        pick_end(p,0,"the trainer knows it no better than the player");return;}
    attribute=AW_DialSkillAttribute(&table,which,read_file,NULL);
    if(attribute>=0 && base>=AW_MwscriptPlayerAttribute(attribute)){
        append(T(AW_DIAL_TEXT_TRAINING_ATTRIBUTE,"You cannot train a skill above its governing attribute."),0);
        pick_end(p,0,"the skill is at its governing attribute");return;}
    /* LEVEL-UP-58: a trained skill counts toward level progress (OpenMW skillLevelUp with the "trainer" source: the
     * level progress and the governing attribute's counter, the skill's own progress kept); the bare raise when the
     * image has no levelling data */
    if(!AW_LevelupRaise(which,AW_RAISE_TRAINER))AW_MwscriptPlayerSkill(which,1);
    SERVICE_CAUSE("training,",train_label[k],train_price[k]);
    AW_MwscriptPlayerGold(-train_price[k]);paid(train_price[k]);AW_TX_SERVICE_END();
    /* TRANSACTIONS-AS-ORIGINAL-75 (TRAINING-TRAVEL-HOURS-NO-REST-75): the two hours are waited, as OpenMW's
     * trainingwindow.cpp lines 222-223 (MechanicsManager::rest(2, false), then the clock): fatigue comes back and the
     * timed effects run (aw_wait.c AW_RestPass, awake). Before, only the clock moved. */
    AW_RestPass(2,0);
    p->skill_after=AW_MwscriptPlayerSkillBase(which);pick_end(p,1,NULL);
    leave_after=1;
}
/* TRANSACTIONS-AS-ORIGINAL-75 (TRAVEL-MENU-AFTER-CONVERSATION-75): OpenMW opens the travel window over the open
 * conversation (mwgui/dialogue.cpp lines 451-453) and prices each destination with MechanicsManager::getBarterOffer
 * (travelwindow.cpp line 83), so the derived disposition the conversation has then (an Admire's change for the talk in
 * it) sets the fare. Here the menu opens once the window has closed (aw_scene.c travel_use), after the goodbye has put
 * the talk's change away: the figures the offer needs are kept when Travel is chosen, for that provider's menu, once. */
static struct {const edict_t *with;aw_dial_person_t player,npc;int disposition;} travel_offer;
static void travel_offer_keep(void){
    int fight,flee;
    memset(&travel_offer,0,sizeof(travel_offer));
    if(!speaker || !AW_MwscriptPersons(speaker_record,speaker_reference,&travel_offer.player,&travel_offer.npc,&fight,&flee))
        return;
    travel_offer.disposition=disposition;travel_offer.with=speaker;
}
int AW_DialTravelOffers(const struct edict_s *e,int *fares,int count){
    int i;
    if(!e || e!=travel_offer.with){memset(&travel_offer,0,sizeof(travel_offer));return 0;}
    for(i=0;i<count;i++)fares[i]=AW_DialBarterOffer(&table,fares[i],1,&travel_offer.player,&travel_offer.npc,
                                                    travel_offer.disposition);
    memset(&travel_offer,0,sizeof(travel_offer));
    return 1;
}
/* DBG-TRAVEL-SERVICE-75: the service rows chosen (Persuasion, Barter, Spells, Travel, ..., Companion Share: the rows
 * above the topics, kind "service" in the screen report), for dbg autodialogue's service step (AW_DialServed): a count,
 * the last one's label as its row shows it, and whether the speaker's Service Refusal kept it shut (that answer's INFO
 * entry). Nothing is chosen through it. */
static unsigned long served_count;
static int served_no;
static long served_entry=-1,refusal_entry=-1;
static char served_name[64];
static void served(const char *name,int refused){
    served_count++;served_no=refused;served_entry=refused?refusal_entry:-1L;
    Q_snprintf(served_name,sizeof(served_name),"%s",name?name:"");
}
/* Service Refusal (OpenMW DialogueManager::checkServiceRefused): before a service opens, the speaker's "Service
 * Refusal" answer under this conversation's conditions; one that holds is said and the service stays shut */
static int service_refused(void){
    int topic=named_topic("service refusal"),answer;
    refusal_entry=-1;
    /* SERVICE-REFUSAL-UNCLOTHED-60: the inverted disposition test; the info it picked is the one shown */
    if(topic<0 || (answer=AW_DialPickRefusal(&conv,topic,&state))<0)return 0;
    refusal_entry=answer<conv.answers?(long)conv.answer[answer].entry:-1L;
    answer_with(topic,answer,"Service Refusal",0);return 1;
}
/* SOUND PARITY (SFX-ALL-MAPPED-73): the conversation's choices sound as the original's, "Menu Click"
 * (OpenMW 0.53 apps/openmw/mwgui/dialogue.cpp Choice::activated 297, Topic::activated 303, Goodbye::activated 309; the
 * topic list's rows and the Goodbye button are buttons: mwinput/mousemanager.cpp 178-185), through the windows' sound
 * player while the menus' click sound is on (aw_ui.c aw_menu_click_sound, UI-CLICK-SOUND-TOGGLE-73) */
int AW_UIClickSound(void);
static void dial_click(void){if(aw_worldui_sound && AW_UIClickSound())(void)aw_worldui_sound("Menu Click");}
/* DIALOGUE-CHOICES-62: the Choice row K picked (a click or Enter, never typed letters): the topic again with its
 * number (OpenMW DialogueManager::questionAnswered: the first answer of the topic whose filters all pass) */
static void pick_choice(int k){
    int topic=choice_topic,answer;
    if(k<0 || k>=choice_count)return;
    dial_click();   /* Choice::activated */
    /* DIALOGUE-CHOICE-LINE-UNMARKED-60: the player's chosen answer is the player's line, in the same heading style
     * as a picked topic's name (the answer follows under it, with no heading of its own) */
    append(choice_text[k],1);
    conv.cond.choice=choice_number[k];choice_count=0;choice_focus=-1;hint_until=0;
    answer=topic>=0 && AW_DialFind(&conv,topic)>=0?AW_DialAnswer(&conv,topic,&state):-1;
    Con_DPrintf("Dialogue: choice %d (row %d) answered by %d\n",choice_number[k],k+1,answer);
    asked(topic,k+1,answer);   /* DBG-AUTODIALOGUE-73 */
    if(answer>=0)answer_with(topic,answer,"",1);  /* answer_of(topic,"") with the answer known */
    else{conv.cond.choice=-1;refresh();}          /* nothing in the topic answers it: the list comes back */
}
/* a row of the list: a topic, or the persuasion page's entries (nothing while a Choice is open: OpenMW
 * DialogueWindow::onSelectListItem while isInChoice) */
static void ask(int r){
    if(r<0 || r>=listed || choice_count || list[r]==CODE_SEPARATOR)return;
    if(list[r]==CODE_PERSUASION){served(label(NULL,r),0);mode=1;refresh();return;}
    if(list[r]==CODE_BACK && self_enchant && mode==9){leave_after=1;return;}   /* the self-enchant page: Back closes it */
    if(list[r]==CODE_BACK){   /* AUTODIAL-NO-SERVICE-ROW-STEP-76: the Training, Spells and Repair pages' Back is a pick too */
        int page=AW_DialPage();aw_ad_pick_t *p=NULL;
        if(page==AW_AD_PAGE_TRAINING || page==AW_AD_PAGE_SPELLS || page==AW_AD_PAGE_REPAIR){p=pick_begin(page,label(NULL,r),0);p->back=1;}
        mode=mode==8?7:mode>=10 && mode<=12?9:0;refresh();
        if(p)pick_end(p,1,NULL);
        return;}
    if(list[r]==CODE_EN_ITEM){mode=10;refresh();return;}
    if(list[r]==CODE_EN_GEM){mode=11;refresh();return;}
    if(list[r]==CODE_EN_STYLE){en_set_style();refresh();return;}
    if(list[r]==CODE_EN_ADD){mode=12;refresh();return;}
    if(list[r]==CODE_EN_REMOVE){if(en && en->effects){en->effects--;en_edit=en->effects-1;en_labels();}refresh();return;}
    if(list[r]==CODE_EN_BUY){en_buy();return;}
    if(list[r]==CODE_EN_NAME)return;
    if(list[r]<=CODE_EN_EFFECT(0) && list[r]>CODE_EN_EFFECT(AW_MADE_EFFECTS)){en_edit=CODE_EN_EFFECT(0)-list[r];en_labels();refresh();return;}
    if(list[r]<=CODE_EN_FIELD(0) && list[r]>CODE_EN_FIELD(5)){en_change(CODE_EN_FIELD(0)-list[r],1);return;}
    if(list[r]<=CODE_EN_PICKITEM(0) && list[r]>CODE_EN_PICKITEM(EN_ITEMS)){
        en_item=CODE_EN_PICKITEM(0)-list[r];en->cast_type=(unsigned char)AW_DialNextCastStyle(en_kind[en_item],3,en_soul(),&table);
        en_labels();mode=9;refresh();return;}
    if(list[r]<=CODE_EN_PICKGEM(0) && list[r]>CODE_EN_PICKGEM(64)){en_gem=CODE_EN_PICKGEM(0)-list[r];en_labels();mode=9;refresh();return;}
    if(list[r]<=CODE_EN_PICK(0) && list[r]>CODE_EN_PICK(SM_KNOWN)){en_add(CODE_EN_PICK(0)-list[r]);return;}
    if(list[r]==CODE_SM_ADD){mode=8;refresh();return;}
    if(list[r]==CODE_SM_REMOVE){if(sm && sm->effects){sm->effects--;sm_edit=sm->effects-1;sm_labels();}refresh();return;}
    if(list[r]==CODE_SM_BUY){sm_buy();return;}
    if(list[r]==CODE_SM_NAME)return;
    if(list[r]<=CODE_SM_EFFECT(0) && list[r]>CODE_SM_EFFECT(AW_MADE_EFFECTS)){sm_edit=CODE_SM_EFFECT(0)-list[r];sm_labels();refresh();return;}
    if(list[r]<=CODE_SM_FIELD(0) && list[r]>CODE_SM_FIELD(5)){sm_change(CODE_SM_FIELD(0)-list[r],1);return;}
    if(list[r]<=CODE_SM_PICK(0) && list[r]>CODE_SM_PICK(SM_KNOWN)){sm_add(CODE_SM_PICK(0)-list[r]);return;}
    if(list[r]<=CODE_TRAIN(0) && list[r]>CODE_TRAIN(3)){train(CODE_TRAIN(0)-list[r]);return;}
    if(list[r]<=CODE_SPELL(0) && list[r]>CODE_SPELL(SPELL_ROWS)){buy_spell(CODE_SPELL(0)-list[r]);return;}
    if(list[r]<=CODE_WARE(0) && list[r]>CODE_WARE(WARE_ROWS)){if(mode==6)mend(CODE_WARE(0)-list[r]);return;}
    if(list[r]==CODE_TRAVEL){
        char name[64];int no;
        Q_snprintf(name,sizeof(name),"%s",label(NULL,r));   /* before the refusal's answer redraws the list */
        no=service_refused();served(name,no);
        if(!no){travel_offer_keep();travel_after=1;}
        return;
    }
    /* DIALOGUE-COMPANION-SHARE-MISSING-68: no service refusal for the share (dialogue.cpp 441-442: not a service) */
    if(list[r]==CODE_COMPANION){served(label(NULL,r),0);share_after=1;return;}
    if(list[r]<=CODE_SERVICE(0) && list[r]>CODE_SERVICE(SERVICES)){
        /* the service windows come one by one (docs/DIALOGUE_FEATURES.md, services row); the refusal already holds */
        char line[80],name[64];
        Q_snprintf(name,sizeof(name),"%s",label(NULL,r));
        if(service_refused()){served(name,1);return;}
        served(name,0);
        if(CODE_SERVICE(0)-list[r]==SERVICE_TRAINING){training_open();return;}
        if(CODE_SERVICE(0)-list[r]==SERVICE_SPELLS){spells_open();return;}
        if(CODE_SERVICE(0)-list[r]==SERVICE_BARTER){bw_open();return;}   /* the Barter window (BARTER-UI-ICONS-62) */
        if(CODE_SERVICE(0)-list[r]==SERVICE_REPAIR){repair_open();return;}
        if(CODE_SERVICE(0)-list[r]==SERVICE_SPELLMAKING){spellmaking_open();return;}
        if(CODE_SERVICE(0)-list[r]==SERVICE_ENCHANTING){enchanting_open();return;}
        Q_snprintf(line,sizeof(line),"(%s: not in this build yet.)",services_shown[CODE_SERVICE(0)-list[r]]);
        append(line,0);return;
    }
    if(list[r]<=CODE_ACTION(0) && list[r]>CODE_ACTION(AW_PERSUADE_KINDS)){persuade(CODE_ACTION(0)-list[r]);refresh();return;}
    ask_topic(list[r]);
}
/* DIALOGUE-LINKS-62: a link asked (a click or Enter on the focused one) as the same topic chosen from the list; none
 * after Goodbye or while a Choice is open (OpenMW DialogueWindow::onTopicActivated is refused then) */
static void ask_link(int h){
    if(h<0 || h>=nhits || hits[h].para<0 || goodbye_only || choice_count || !link_on(hits[h].topic))return;
    dial_click();   /* Topic::activated */
    ask_topic(hits[h].topic);
}
/* the next (DIR 1) or previous (-1) link on screen, wrapping */
static void step_link(int dir){
    if(!nhits){focus=-1;return;}
    focus=dir>0?(focus+1)%nhits:(focus<=0?nhits-1:focus-1);
}
/* the Goodbye button under the pointer (the drawing's row under the list) */
static int on_goodbye(int mouse_x,int mouse_y){
    return mouse_x>=list_x() && mouse_x<list_x()+LIST_W && mouse_y>=button_y()-1 && mouse_y<button_y()-1+row_h();
}
/* DIALOGUE-CHOICES-62: the keys while a Choice is open: Up/Down (and Left/Right) choose a row, Enter picks it, a click
 * on a row picks it; typed letters, the list, the links and a click outside do nothing, Goodbye and Escape only show
 * the hint (DIALOGUE-GOODBYE-BLOCKED-HINT-67; the original and OpenMW 0.51 keep the conversation until a row is
 * picked). -1: the key goes on (the scrolling keys and the bars). */
static int choice_key(int k,int mouse_x,int mouse_y){
    switch(k){
    case K_UPARROW:case K_LEFTARROW:choice_focus=AW_DialChoiceStep(choice_count,choice_focus,-1);scroll=0;return 1;
    case K_DOWNARROW:case K_RIGHTARROW:choice_focus=AW_DialChoiceStep(choice_count,choice_focus,1);scroll=0;return 1;
    case K_ENTER:if(choice_focus>=0)pick_choice(choice_focus);return 1;
    /* DIALOGUE-GOODBYE-BLOCKED-HINT-67: Goodbye chosen (Escape or its button) while the Choice waits: the hint */
    case K_ESCAPE:hint_until=realtime+AW_MsgBoxSeconds(CONTINUE_FIRST);return 1;
    case K_MOUSE1:{
        int b=bar_at(mouse_x,mouse_y),c;
        bar_drag=-1;
        if(b>=0){bar_click(b,mouse_y);return 1;}
        if(on_goodbye(mouse_x,mouse_y)){hint_until=realtime+AW_MsgBoxSeconds(CONTINUE_FIRST);return 1;}
        if((c=AW_DialChoiceAt(hits,nhits,mouse_x,mouse_y,row_h()))>=0)pick_choice(c);
        return 1;}
    case K_PGUP:case K_PGDN:case K_MWHEELUP:case K_MWHEELDOWN:return -1;
    default:return 1;
    }
}
/* DIALOGUE-WINDOW-LAYOUT-57: an arrow that landed on the divider row goes on in the same direction (the list box cannot skip) */
static void step_over(int dir){
    int s=AW_ListBoxSelected(&box);
    if(s>=0 && s<listed && list[s]==CODE_SEPARATOR)AW_ListBoxKey(&box,dir);
}
static int key(int k,int mouse_x,int mouse_y){
    int r=AW_LB_NONE;
    if(ew_on())return ew_key(k,mouse_x,mouse_y);   /* ENCHANT-WINDOW-73: the Enchanting window takes every key */
    if(bw_on())return bw_key(k,mouse_x,mouse_y);   /* BARTER-UI-ICONS-62: so does the Barter window */
    if(choice_count){int c=choice_key(k,mouse_x,mouse_y);if(c>=0)return c?!fight_started && !travel_after && !leave_after && !share_after:0;}
    if(k==K_ESCAPE)return 0;         /* aw_worldui.c gives the window Esc while a Choice is open; after it, Esc closes */
    switch(k){
    /* DIALOGUE-ARROWS-MOVE-POINTER-60, DIALOGUE-LINKS-62: the arrows work in the focused pane (OpenMW 0.51
     * DialogueWindow's keyboard and controller focus): in the topic list they move the highlighted topic, in the
     * conversation text they step through its links (the current one on a band) and Enter asks it; Tab switches */
    case K_UPARROW:
        if(pane==PANE_TEXT){step_link(-1);return 1;}
        r=AW_ListBoxKey(&box,AW_LBKEY_UP);step_over(AW_LBKEY_UP);break;
    case K_DOWNARROW:
        if(pane==PANE_TEXT){step_link(1);return 1;}
        r=AW_ListBoxKey(&box,AW_LBKEY_DOWN);step_over(AW_LBKEY_DOWN);break;
    case K_TAB:pane=pane==PANE_TEXT?PANE_LIST:PANE_TEXT;focus=-1;return 1;
    case K_PGUP:scroll+=text_rows()-1;break;                  /* the conversation text */
    case K_PGDN:scroll-=text_rows()-1;break;
    case K_HOME:r=AW_ListBoxKey(&box,AW_LBKEY_HOME);break;
    case K_END:r=AW_ListBoxKey(&box,AW_LBKEY_END);break;
    case K_BACKSPACE:case K_DEL:
        if(mode==7 && sm){size_t n=strlen(sm->name);if(n){sm->name[n-1]=0;sm_labels();}return 1;}   /* the name */
        if(mode==9 && en){size_t n=strlen(en->name);if(n){en->name[n-1]=0;en_labels();}return 1;}
        r=AW_ListBoxKey(&box,AW_LBKEY_BACKSPACE);break;
    case K_LEFTARROW:case K_RIGHTARROW:
        if(pane==PANE_TEXT){step_link(k==K_RIGHTARROW?1:-1);return 1;}   /* the previous / next link; Enter asks it */
        if(mode==7){int s=AW_ListBoxSelected(&box);
            if(s>=0 && s<listed && list[s]<=CODE_SM_FIELD(0) && list[s]>CODE_SM_FIELD(5))
                sm_change(CODE_SM_FIELD(0)-list[s],k==K_LEFTARROW?-1:1);}
        if(mode==9){int s=AW_ListBoxSelected(&box);
            if(s>=0 && s<listed && list[s]<=CODE_EN_FIELD(0) && list[s]>CODE_EN_FIELD(5))
                en_change(CODE_EN_FIELD(0)-list[s],k==K_LEFTARROW?-1:1);}
        return 1;
    case K_ENTER:
        if(pane==PANE_TEXT && focus>=0 && focus<nhits){ask_link(focus);return 1;}
        if(pane==PANE_TEXT)return 1;                          /* no link chosen: nothing to ask */
        r=AW_ListBoxKey(&box,AW_LBKEY_CHOOSE);break;
    case K_MWHEELUP:if(mouse_x<list_x())scroll+=3;else{r=AW_ListBoxKey(&box,AW_LBKEY_UP);step_over(AW_LBKEY_UP);}break;
    case K_MWHEELDOWN:if(mouse_x<list_x())scroll-=3;else{r=AW_ListBoxKey(&box,AW_LBKEY_DOWN);step_over(AW_LBKEY_DOWN);}break;
    case K_MOUSE1:
        if(on_goodbye(mouse_x,mouse_y)){dial_click();return 0;}   /* Goodbye: a button (Goodbye::activated) */
        {int b=bar_at(mouse_x,mouse_y);bar_drag=-1;           /* DIALOGUE-SCROLLBARS-62: a pane's bar */
            if(b>=0){bar_click(b,mouse_y);return 1;}}
        {int h=AW_DialLinkHit(hits,nhits,mouse_x,mouse_y,row_h());   /* a link in the conversation: ask its topic */
            if(h>=0){ask_link(h);return 1;}}
        if(mouse_x>=list_x() && mouse_x<list_x()+LIST_W && mouse_y>=list_y()-1 && mouse_y<list_y()-1+list_rows()*row_h()){
            int was=box.selection;
            Con_DPrintf("Dial click at %d %d: list line %d (generation %lu)\n",mouse_x,mouse_y,(mouse_y-(list_y()-1))/row_h(),layout_gen);
            pane=PANE_LIST;focus=-1;r=AW_ListBoxClick(&box,(mouse_y-(list_y()-1))/row_h());
            {int s=AW_ListBoxSelected(&box);   /* the divider row is no choice: the selection stays where it was */
             if(s>=0 && s<listed && list[s]==CODE_SEPARATOR){box.selection=was;r=AW_LB_NONE;}}
            if(r==AW_LB_CHOSEN)dial_click();}   /* a row of the list is a button (mousemanager.cpp 178-185) */
        else if(mouse_x<BOX_X || mouse_x>=BOX_X+BOX_W || mouse_y<BOX_Y || mouse_y>=BOX_Y+BOX_H)return 0;
        break;
    default:
        if(mode==9 && en && k>=32 && k<127){   /* typing names the enchanted item */
            size_t n=strlen(en->name);
            if(n<sizeof(en->name)-1){en->name[n]=(char)k;en->name[n+1]=0;en_labels();}
            return 1;
        }
        if(mode==7 && sm && k>=32 && k<127){   /* typing names the spell (up to 31 characters) */
            size_t n=strlen(sm->name);
            if(n<sizeof(sm->name)-1){sm->name[n]=(char)k;sm->name[n+1]=0;sm_labels();}
            return 1;
        }
        if(k>=32 && k<127){pane=PANE_LIST;focus=-1;AW_ListBoxType(&box,k);}   /* typing searches the topics */
        break;
    }
    if(scroll<0)scroll=0;
    if(r==AW_LB_CHOSEN)ask(AW_ListBoxSelected(&box));
    /* the speaker attacks, or a service or the share opens: the conversation ends */
    return !fight_started && !travel_after && !leave_after && !share_after;
}

int AW_DialWindowOpen(edict_t *e,const char *greeting,int again){
    aw_glut_cond_t cond;int k;keydest_t was=key_dest;
    double t0=Sys_FloatTime();unsigned long r0=AW_MwscriptStringReads();   /* DIALOGUE-CLOSE-FRAME-FREEZE-59: the open's cost */
    /* per phase: ms and dialogue-table reads, printed in one line (load speaker facts file services ui converse names
     * sync greet refresh panel) */
    enum{PH_LOAD,PH_SPEAKER,PH_FACTS,PH_FILE,PH_SERVICES,PH_UI,PH_CONVERSE,PH_NAMES,PH_SYNC,PH_GREET,PH_REFRESH,PH_PANEL,PH_N};
    static const char *ph_name[PH_N]={"load","speaker","facts","file","services","ui","converse","names","sync","greet",
                                      "refresh","panel"};
    int ph_ms[PH_N];unsigned long ph_reads[PH_N];double tp=t0;unsigned long fr=file_reads;int ph=0;
#define PHASE() do{double tn_=Sys_FloatTime();ph_ms[ph]=(int)((tn_-tp)*1000);ph_reads[ph]=file_reads-fr;tp=tn_;fr=file_reads;ph++;}while(0)
    /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the opener its caller named is this open's, whatever comes of it */
    Q_snprintf(open_how,sizeof(open_how),"%s",opened_how);opened_how[0]=0;
    /* SELLUS-GRAVIUS-GREETING-ONLY-64: every refusal says why on the console (the talk then stays a subtitle) */
    if(active || !e)return 0;
    if(!load()){Con_Printf("Dialogue: the dialogue table is not loaded; %s answers with a line only.\n",pr_strings+e->v.netname);return 0;}
    PHASE();
    if((row=AW_GlutSpeaker(e,again,&cond,&state))<0 || row>=table.npcs){
        eval_t *id=GetEdictFieldValue(e,"aw_source_id");
        /* DIALOGUE-COMPANION-SHARE-MISSING-68: a companion with no conversation (the Good Beast, the pack rat) opens its
         * share window instead (OpenMW 0.53 dialogue.cpp 495-503: no greeting, a companion: the share at once) */
        if(AW_MwscriptCompanionShare(e)){Con_Printf("Dialogue: %s has no conversation; its Companion Share opens.\n",
                                                    pr_strings+e->v.netname);return 1;}
        Con_Printf("Dialogue: no dialogue row for %s (record %s); a line only.\n",pr_strings+e->v.netname,
                   id && id->string?pr_strings+id->string:"?");
        return 0;
    }
    PHASE();
    {   /* the derived disposition: the bar, and what every Disposition test of this conversation reads */
        eval_t *id=GetEdictFieldValue(e,"aw_source_id"),*ref=GetEdictFieldValue(e,"aw_ref");
        AW_MwscriptDispositionFacts(id && id->string?pr_strings+id->string:NULL,ref?(uint32_t)ref->_float:0,
                                    cond.disposition,cond.faction,&facts);
        cond.disposition=disposition=AW_DialDisposition(&table,&facts,1);
        Q_snprintf(speaker_record,sizeof(speaker_record),"%s",id && id->string?pr_strings+id->string:"");
        speaker_reference=ref?(unsigned long)ref->_float:0;
        person=strcmp(pr_strings+e->v.classname,"aw_creature") &&   /* DIALOGUE-WINDOW-LAYOUT-57 */
               !(aw_actor_creature && aw_actor_creature(e)==1);
        original_base=current_base=facts.base;permanent_change=0;mode=0;fight_started=travel_after=leave_after=0;
        share_after=0;
        /* DIALOGUE-COMPANION-SHARE-MISSING-68: the entry's word, the game's own (Tribunal, Bloodmoon), read once */
        {static int word_read;
         if(!word_read++ && !AW_LevelupGameText("sCompanionShare",companion_word,sizeof(companion_word)))companion_word[0]=0;}
        choice_count=0;choice_topic=-1;goodbye_only=0;train_count=sale_count=0;
        AW_MwscriptResultsPrepare();   /* MWSCRIPT-RESULT-LONG-FRAME-62: the results' index, once per load (in "facts") */
    }
    PHASE();
    if(COM_FOpenFile((char *)path,&file)<0 || !file){file=NULL;Con_Printf("Dialogue: %s does not open; a line only.\n",path);return 0;}
    file_start=ftell(file);
    if(!read_cache)read_cache=(aw_dial_cache_t *)AW_TryMalloc(sizeof(aw_dial_cache_t));   /* kept for the session */
    if(read_cache)AW_DialCacheInit(read_cache,read_disk,NULL,file_size);
    PHASE();
    services=AW_DialServices(&table,row,read_file,NULL);     /* one read: the speaker's service flags */
    /* TRANSACTIONS-AS-ORIGINAL-75: the speaker's gold restocked as the conversation opens (OpenMW 0.53 mwgui/dialogue.cpp
     * 519-541, every conversation); a merchant that buys (any barter flag but Spells, 0x800) keeps the minute */
    (void)AW_MwscriptMerchantRestock(speaker_record,speaker_reference,(services&0x37FF)!=0);
    PHASE();
    if((ui_texts=(char *)AW_TryMalloc((size_t)AW_DIAL_UI_TEXT*AW_DIAL_TEXTS))!=NULL &&
       !AW_DialUiTexts(&table,read_file,NULL,ui_texts)){free(ui_texts);ui_texts=NULL;}   /* else the fallback words */
    if(!(buffer=(unsigned char *)AW_TryMalloc(AW_DIAL_BUFFER)) || !(history=(char *)AW_TryMalloc(HISTORY)) ||
       !(paras=(para_t *)AW_TryMalloc(sizeof(para_t)*PARAS))){
        Con_Printf("Dialogue: not enough memory.\n");release();return 0;
    }
    PHASE();
    if(!AW_DialConverse(&conv,&table,row,&cond,read_file,NULL,buffer,AW_DIAL_BUFFER)){
        Con_Printf("Dialogue: the conversation could not be read.\n");release();return 0;
    }
    PHASE();
    if(!(names=(char *)AW_TryCalloc((size_t)(conv.topics>0?conv.topics:1),NAME_CHARS))){release();return 0;}
    for(k=0;k<conv.topics;k++){
        int length;long at=AW_DialTopicName(&table,conv.topic[k].topic,&length);
        if(length>NAME_CHARS-1)length=NAME_CHARS-1;
        if(at>=0 && read_file(NULL,at,names+NAME_CHARS*k,length))names[NAME_CHARS*k+length]=0;
    }
    PHASE();
    speaker=e;history_len=0;nparas=0;nhits=0;focus=-1;scroll=0;pane=PANE_LIST;
    topics_sync();                   /* the saved known topics: a loaded game, AddTopic since the last conversation */
    PHASE();
    greeted_topic=-1;greeted_entry=-1;
    if(!greet()){                    /* the voice table's line when the dialogue table has no greeting for this speaker */
        char ranked[1024];
        if(!fill_line(greeting && *greeting?greeting:"...",ranked,sizeof(ranked)))
            rank_defines(greeting && *greeting?greeting:"...",ranked,sizeof(ranked));
        append(ranked,0);
    }
    PHASE();
    memset(&box,0,sizeof(box));
    refresh();
    PHASE();
    if(key_dest==key_console)key_dest=key_game;
    active=1;
    bar_drag=-1;
    /* RC2-SELLUS-NO-TALK-65: the dialogue window's own opener (no opening menu rule), and its refusal on the console */
    if(!AW_WorldUIOpenDialoguePanel(draw,key,closed)){
        Con_Printf(aw_census_take_refused && aw_census_take_refused()?
                   "Dialogue: not before the character sheet is done (the registration comes first).\n":
                   "Dialogue: the window cannot open now (another window, the console or a scene holds the screen).\n");
        key_dest=was;release();return 0;
    }
    aw_worldui_panel_drag=bar_dragged;
    aw_worldui_panel_holds_escape=choice_count>0;   /* DIALOGUE-CHOICES-62: a greeting's Choice must be answered */
    PHASE();
#undef PHASE
    {   char line[400];int n=0,i;
        for(i=0;i<ph && n<(int)sizeof(line)-32;i++)
            n+=Q_snprintf(line+n,sizeof(line)-n," %s %d/%lu",ph_name[i],ph_ms[i],ph_reads[i]);
        Con_Printf("Dialogue: window open in %d ms, %lu script-file string reads; phases ms/reads:%s\n",
                   (int)((Sys_FloatTime()-t0)*1000),AW_MwscriptStringReads()-r0,line);
    }
    if(aw_event_dialogue){   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: who opened it, the speaker, the greeting */
        char name[NAME_CHARS];topic_name_of(greeted_topic,name,sizeof(name));
        aw_event_dialogue(0,open_how[0]?open_how:"the player's activation",speaker_record,speaker_reference,
                          greeted_topic>=0?name:"",0,greeted_entry);
    }
    return 1;
}
/* ENCHANTING-61: self-enchanting (OpenMW EnchantingDialog::setSoulGem: the player the enchanter, Create in place of
 * Buy, no price): the window with the enchant page only, no speaker and no conversation; the table's settings and the
 * game's words as at an enchanter; Back, Goodbye and Escape close it; a made item closes it too */
int AW_DialEnchantSelfOpen(int gem){
    keydest_t was=key_dest;
    if(active)return 0;
    if(!load()){Con_Printf("Enchanting: the dialogue table is not loaded.\n");return 0;}
    if(COM_FOpenFile((char *)path,&file)<0 || !file){file=NULL;Con_Printf("Enchanting: %s does not open.\n",path);return 0;}
    file_start=ftell(file);
    if(!read_cache)read_cache=(aw_dial_cache_t *)AW_TryMalloc(sizeof(aw_dial_cache_t));
    if(read_cache)AW_DialCacheInit(read_cache,read_disk,NULL,file_size);
    if((ui_texts=(char *)AW_TryMalloc((size_t)AW_DIAL_UI_TEXT*AW_DIAL_TEXTS))!=NULL &&
       !AW_DialUiTexts(&table,read_file,NULL,ui_texts)){free(ui_texts);ui_texts=NULL;}
    if(!(history=(char *)AW_TryMalloc(HISTORY)) || !(paras=(para_t *)AW_TryMalloc(sizeof(para_t)*PARAS))){
        Con_Printf("Enchanting: not enough memory.\n");release();return 0;
    }
    memset(&conv,0,sizeof(conv));speaker=NULL;person=0;speaker_record[0]=0;speaker_reference=0;disposition=0;
    original_base=current_base=0;permanent_change=0;fight_started=travel_after=leave_after=share_after=0;
    choice_count=0;choice_topic=-1;goodbye_only=0;train_count=sale_count=0;services=0;
    history_len=0;nparas=0;nhits=0;focus=-1;scroll=0;pane=PANE_LIST;
    self_enchant=1;
    memset(&box,0,sizeof(box));
    enchanting_open();
    if(!en || !en_label){release();return 0;}
    en_gem=gem>=0 && gem<AW_GemCount()?gem:-1;
    en_labels();refresh();
    if(key_dest==key_console)key_dest=key_game;
    active=1;bar_drag=-1;
    if(!AW_WorldUIOpenDialoguePanel(draw,key,closed)){
        Con_Printf("Enchanting: the window cannot open now (another window, the console or a scene holds the screen).\n");
        key_dest=was;release();return 0;
    }
    aw_worldui_panel_drag=bar_dragged;aw_worldui_panel_holds_escape=ew_on();   /* the window's Esc (ENCHANT-WINDOW-73) */
    Con_DPrintf("Enchanting: self, gem entry %d, %d enchantable things\n",en_gem,en_items);
    return 1;
}
int AW_DialWindowActive(void){return active;}
/* DBG-INTERACT-FIND-LADDER-75: the open window's speaker, NULL none (aw_interact.c: a talk is proven by whose it is) */
struct edict_s *AW_DialWindowSpeaker(void);
struct edict_s *AW_DialWindowSpeaker(void){return active?speaker:NULL;}
/* RankRequirement (FACTION-RANK-58, aw_mwhost.c's live conditions): the faction's requirement row read from the
 * table (the open conversation's file, else opened for the read), the last row kept (116 bytes for the session) so a
 * greeting's or a topic's conditions read the disk once per faction in a row. */
static long rank_req_at=-1;static unsigned char rank_req_row[AW_DIAL_RANK_REQ];
static int read_rank_req(void *user,long offset,void *out,long bytes){
    FILE *f=file;long start=file_start;int ok;
    (void)user;
    if(bytes!=AW_DIAL_RANK_REQ || offset<0)return 0;
    if(offset!=rank_req_at){
        if(!f){if(COM_FOpenFile((char *)path,&f)<=0 || !f){if(f)fclose(f);return 0;}start=ftell(f);}
        ok=!fseek(f,start+offset,SEEK_SET) && fread(rank_req_row,1,AW_DIAL_RANK_REQ,f)==AW_DIAL_RANK_REQ;
        if(f!=file)fclose(f);
        if(!ok){rank_req_at=-1;return 0;}
        rank_req_at=offset;
    }
    memcpy(out,rank_req_row,AW_DIAL_RANK_REQ);
    return 1;
}
int AW_DialWindowReaction(const char *a,const char *b){   /* v0.0.63: GetFactionReaction (aw_mwhost.c) */
    return load()?AW_DialReaction(&table,a,b):0;
}
int AW_DialWindowRankRequirement(const char *faction,int rank,const short *attributes,const short *skills,int reputation){
    if(!load())return 0;
    return AW_DialRankRequirement(&table,faction,rank,attributes,skills,reputation,read_rank_req,NULL);
}
/* FACTION-STATS-PAGE-64: BYTES at OFFSET of the table (the open conversation's file, else opened for the read) */
static int read_table(long offset,void *out,long bytes){
    FILE *f=file;long start=file_start;int ok;
    if(offset<0)return 0;
    if(!f){if(COM_FOpenFile((char *)path,&f)<=0 || !f){if(f)fclose(f);return 0;}start=ftell(f);}
    ok=!fseek(f,start+offset,SEEK_SET) && fread(out,1,bytes,f)==(size_t)bytes;
    if(f!=file)fclose(f);
    return ok;
}
static void rank_name(const char *faction,int rank,char *out,int size){
    char name[AW_DIAL_FACTION_ID];long at=AW_DialRankAt(&table,faction,rank);int i;
    out[0]=0;
    if(at<0 || !read_table(at,name,AW_DIAL_FACTION_ID))return;
    for(i=0;i<size-1 && i<AW_DIAL_FACTION_ID && name[i];i++)out[i]=name[i];
    out[i]=0;
}
/* the stats page's standing (aw_statswin.h aw_stats_standing): the members' factions with the rank's name and the
 * next rank's needs (the requirement row: u8 attribute x2, u8 skill x7, 3 zeros, then per rank s16 attribute 1,
 * attribute 2, one skill, two skills, faction reputation; aw_dial.c AW_DialRankRequirement), the reputation and
 * the bounty; at most 2 rank-name reads and one row read per faction, once per opening */
static int stats_standing(aw_stats_sheet_t *s){
    int i,n=AW_StandingCount(),k;
    s->reputation=AW_StandingReputation();s->bounty=AW_StandingCrime();s->factions=0;
    for(i=0;i<n && s->factions<AW_STATS_FACTIONS;i++){
        const char *id=AW_StandingAt(i);int rank=AW_StandingRank(id);aw_stats_faction_t *f;unsigned char r[AW_DIAL_RANK_REQ];
        if(!id || rank<0)continue;                        /* known by a reputation alone: not a member */
        f=&s->faction[s->factions++];memset(f,0,sizeof(*f));
        for(k=0;k<(int)sizeof(f->name)-1 && id[k];k++)f->name[k]=id[k];
        f->expelled=(unsigned char)(AW_StandingExpelled(id)!=0);f->reputation=(short)AW_StandingFactionReputation(id);
        if(!load())continue;
        rank_name(id,rank,f->rank,sizeof(f->rank));
        if(rank+1<AW_DIAL_RANKS)rank_name(id,rank+1,f->next,sizeof(f->next));
        if(f->next[0]){
            long at=AW_DialRankReqAt(&table,id);
            if(at>=0 && read_rank_req(NULL,at,r,AW_DIAL_RANK_REQ) && AW_DialRankNeeds(r,rank+1,f->attribute,f->need))
                f->has_next=1;
        }
    }
    return 1;
}
/* The journal's topic pages (aw_worldui.c): a topic's name and a heard entry's text from the table, the file opened
 * for the read when no conversation holds it. 1 read. */
static int read_journal(long at,char *out,int capacity){
    FILE *f=file;long start=file_start;int n;
    out[0]=0;
    if(at<0)return 0;
    if(!f){if(COM_FOpenFile((char *)path,&f)<=0 || !f){if(f)fclose(f);return 0;}start=ftell(f);}
    n=fseek(f,start+at,SEEK_SET)?0:(int)fread(out,1,(size_t)(capacity-1),f);
    if(f!=file)fclose(f);
    out[n<0?0:n]=0;
    return n>0;
}
int AW_DialWindowTopicName(int topic,char *out,int capacity){
    int length;long at;
    out[0]=0;
    if(!load() || (at=AW_DialTopicName(&table,topic,&length))<0)return 0;
    if(!read_journal(at,out,capacity))return 0;
    if(length<capacity)out[length]=0;
    return 1;
}
int AW_DialWindowEntryText(int entry,char *out,int capacity){
    unsigned char entry_row[AW_DIAL_ENTRY_ROW+1];char raw[1024];long text;int i,k=0;
    out[0]=0;
    if(!load() || entry<0 || entry>=table.entries || !read_journal(table.at_entries+(long)AW_DIAL_ENTRY_ROW*entry,(char *)entry_row,sizeof(entry_row)))return 0;
    text=((long)entry_row[0]<<24)|((long)entry_row[1]<<16)|((long)entry_row[2]<<8)|entry_row[3];
    if(text==(long)AW_DIAL_NONE32 || !read_journal(table.at_texts+text,raw,sizeof(raw)))return 0;
    for(i=0;raw[i] && k<capacity-1;i++)if(raw[i]!=0x40 && raw[i]!=0x23)out[k++]=raw[i];   /* the link markers dropped */
    out[k]=0;
    return 1;
}
/* the NPC's own facts into C, once, when its slot is made (the cell's load): the only reads of the aggro's disposition */
void AW_DialNpcPrepare(edict_t *e,aw_dial_npc_cache_t *c){
    aw_dial_facts_t f;eval_t *id,*ref;aw_glut_cond_t cond;aw_glut_state_t s;
    memset(c,0,sizeof(*c));c->ready=-1;
    if(!e || !load() || AW_GlutSpeaker(e,0,&cond,&s)<0)return;
    id=GetEdictFieldValue(e,"aw_source_id");ref=GetEdictFieldValue(e,"aw_ref");
    AW_MwscriptDispositionFacts(id && id->string?pr_strings+id->string:NULL,ref?(uint32_t)ref->_float:0,cond.disposition,
                                cond.faction,&f);
    c->same_race=(signed char)f.same_race;c->base=(short)cond.disposition;
    Q_snprintf(c->faction,sizeof(c->faction),"%s",cond.faction?cond.faction:"");
    c->actor_row=AW_MwscriptActorRow(id && id->string?pr_strings+id->string:NULL);
    c->ready=1;
}
/* on the engage tick: no file read (only the cached facts, the actor record in memory and the player's side) */
int AW_DialNpcDisposition(edict_t *e,const aw_dial_npc_cache_t *c){
    aw_dial_facts_t f;eval_t *ref;
    if(!e || !c || c->ready<=0 || !resident)return 50;
    ref=GetEdictFieldValue(e,"aw_ref");
    memset(&f,0,sizeof(f));
    AW_MwscriptDispositionNow(c->actor_row,ref?(unsigned long)ref->_float:0,c->base,&f);
    f.same_race=c->same_race;f.faction=c->faction[0]?c->faction:NULL;
    return AW_DialDisposition(&table,&f,1);
}
/* GetDisposition's value (aw_dial.h; aw_mwhost.c disposition_derived): the conversation's rule over the table */
int AW_DialWindowDerived(const aw_dial_facts_t *f,int own){
    if(!f || !load())return own<0?0:own>100?100:own;
    return AW_DialDisposition(&table,f,1);
}

/* dbg npcs talk [record id] (aw_debug.c): Talk with the nearest NPC or talking creature that can be talked to (or the named record), as E does on
 * the one under the crosshair, the player turned to face it; for checks and pictures (the window is the same). */
void AW_DialWindowTalk(const char *want){
    edict_t *p,*e,*best=NULL;int i;float best_d=1e9f,d;vec3_t delta;
    eval_t *v;
    if(!sv.active || svs.maxclients<1 || !(p=svs.clients[0].edict)){Con_Printf("Not in a game.\n");return;}
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        /* a talking creature too (its row since DIALOGUE-CREATURE-SPEAKERS-66; DIALOGUE-WINDOW-LAYOUT-57's pictures) */
        if(e->free || (strcmp(pr_strings+e->v.classname,"aw_npc") && strcmp(pr_strings+e->v.classname,"aw_creature")) ||
           !AW_CanTalk(e) || AW_GlutNpcOf(e)<0)continue;
        if(want){v=GetEdictFieldValue(e,"aw_source_id");if(!v || !v->string || Q_strcasecmp(pr_strings+v->string,(char *)want))continue;}
        VectorSubtract(e->v.origin,p->v.origin,delta);d=Length(delta);
        if(d<best_d){best_d=d;best=e;}
    }
    if(!best){Con_Printf("No NPC to talk to%s%s.\n",want?" named ":"",want?want:"");return;}
    VectorSubtract(best->v.origin,p->v.origin,delta);delta[2]=0;
    p->v.angles[0]=0;p->v.angles[1]=(float)(atan2(delta[1],delta[0])*180/M_PI);p->v.angles[2]=0;p->v.fixangle=1;
    Con_Printf("Talk: %s (%.0f units)\n",pr_strings+best->v.netname,best_d);
    AW_DialWindowOpenedBy("dbg npcs talk");   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 */
    if(!AW_DialWindowTalkTo(best))Con_Printf("Talk: no dialogue window for this NPC.\n");
    AW_DialWindowOpenedBy(NULL);
}
/* The conversation with E, as the player's use opens it (its first-meeting or again greeting, the voice table's
 * line without one): dbg npcs talk above, and a script's Activate on an NPC (aw_mwhost.c object_activate: the census
 * clerk's CharGenClassNPC takes his use with OnActivate and passes it on; CENSUS-INTRO-SCRIPTS-62). 1 opened. */
int AW_DialWindowTalkTo(edict_t *best){
    eval_t *v,*count;char text[1024];
    if(!best || best->free || active)return 0;
    count=GetEdictFieldValue(best,"aw_manual_count");
    v=GetEdictFieldValue(best,count && count->_float>0?"aw_greeting_again":"aw_greeting");
    if((!v || !v->string || !pr_strings[v->string]) && count && count->_float>0)v=GetEdictFieldValue(best,"aw_greeting");
    if(v && v->string && pr_strings[v->string])AW_ExpandDialogue(text,sizeof(text),pr_strings+v->string);
    else if(!AW_GlutConverse(best,count && count->_float>0,text,sizeof(text)))text[0]=0;
    if(count)count->_float+=1;
    return AW_DialWindowOpen(best,text,count && count->_float>1);
}
/* dbg mwscript result TOPIC NPC [N] (MWSCRIPT-PLAYER-CONTROL-62's test aid, aw_dial.h): the conversation is read as
 * AW_DialWindowOpen reads it (the speaker's row, its disposition, every candidate of its topics into the buffer) but
 * nothing is shown, no greeting is said and no topic becomes known; the chosen answer's result script runs through
 * AW_MwscriptRunResult, as run_result runs it; then everything is given back. Choice and ClearInfoActor in the result
 * do nothing here (no conversation is open). The cost: one conversation read (as a Talk), at a console command only. */
int AW_DialWindowRunResult(const char *topic_name,const char *npc,int nth){
    edict_t *e=NULL;aw_glut_cond_t cond;int i,k,topic=-1,answer=-1,first=0,count=0,n,ran=0;
    char name[NAME_CHARS];static char script[RESULT_TEXT];long at;
    if(active){Con_Printf("dbg mwscript result: close the dialogue window first.\n");return 0;}
    if(!sv.active || svs.maxclients<1 || !svs.clients[0].edict){Con_Printf("Not in a game.\n");return 0;}
    for(i=1;i<sv.num_edicts && !e;i++){
        edict_t *x=EDICT_NUM(i);eval_t *v;
        if(x->free || AW_GlutNpcOf(x)<0 || !(v=GetEdictFieldValue(x,"aw_source_id")) || !v->string)continue;
        if(!Q_strcasecmp(pr_strings+v->string,(char *)npc))e=x;
    }
    if(!e){Con_Printf("dbg mwscript result: no NPC %s with dialogue is loaded here.\n",npc);return 0;}
    if(!load() || (row=AW_GlutSpeaker(e,0,&cond,&state))<0 || row>=table.npcs){
        Con_Printf("dbg mwscript result: no dialogue table row for %s.\n",npc);return 0;}
    {   eval_t *id=GetEdictFieldValue(e,"aw_source_id"),*ref=GetEdictFieldValue(e,"aw_ref");
        AW_MwscriptDispositionFacts(id && id->string?pr_strings+id->string:NULL,ref?(uint32_t)ref->_float:0,
                                    cond.disposition,cond.faction,&facts);
        cond.disposition=disposition=AW_DialDisposition(&table,&facts,1);
        Q_snprintf(speaker_record,sizeof(speaker_record),"%s",id && id->string?pr_strings+id->string:"");
        speaker_reference=ref?(unsigned long)ref->_float:0;
    }
    if(COM_FOpenFile((char *)path,&file)<0 || !file){file=NULL;Con_Printf("dbg mwscript result: no dialogue table.\n");return 0;}
    file_start=ftell(file);
    if(read_cache)AW_DialCacheInit(read_cache,read_disk,NULL,file_size);
    if(!(buffer=(unsigned char *)AW_TryMalloc(AW_DIAL_BUFFER)) ||
       !AW_DialConverse(&conv,&table,row,&cond,read_file,NULL,buffer,AW_DIAL_BUFFER)){
        Con_Printf("dbg mwscript result: the conversation could not be read.\n");release();return 0;}
    for(k=0;k<conv.topics && topic<0;k++){
        int length;at=AW_DialTopicName(&table,conv.topic[k].topic,&length);
        if(length>NAME_CHARS-1)length=NAME_CHARS-1;
        if(at<0 || !read_file(NULL,at,name,length))continue;
        name[length]=0;
        if(!Q_strcasecmp(name,(char *)topic_name)){topic=conv.topic[k].topic;first=conv.topic[k].first;count=conv.topic[k].count;}
    }
    if(topic<0)Con_Printf("dbg mwscript result: %s has no topic %s.\n",npc,topic_name);
    else if(nth>0 && nth>count)Con_Printf("dbg mwscript result: %s has %d answers on %s.\n",npc,count,topic_name);
    else{
        answer=nth>0?first+nth-1:AW_DialAnswer(&conv,topic,&state);
        if(answer<0)Con_Printf("dbg mwscript result: %s gives no answer on %s now (N picks one: 1 to %d).\n",npc,topic_name,count);
        else if((at=AW_DialScriptAt(&conv,answer))<0)
            Con_Printf("dbg mwscript result: %s's answer %d on %s has no result script.\n",npc,answer-first+1,topic_name);
        else{
            read_string(at,script,sizeof(script));
            if((n=(int)strlen(script))>0){
                choice_count=0;choice_topic=topic;
                result_from(answer,topic);
                AW_TX_DEAL_OPEN();   /* DBG-GOLD-TRANSACTION-LOG-75: as run_result */
                i=AW_MwscriptRunResult(speaker_record,speaker_reference,script,n);
                result_deal_close();
                result_from(-1,-1);
                ran=i>0;
                Con_Printf("dbg mwscript result: %s, %s, answer %d of %d: %s\n%s\n",npc,topic_name,answer-first+1,count,
                           i>0?"ran":i<0?"did not compile":"no compiled script",script);
            }
        }
    }
    release();
    return ran;
}
static int journal_entry_filled(int entry,char *out,int capacity){   /* the entry with its %-values filled */
    char said[1024];int i,k=0;
    /* JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67: as it was said when kept, without the link marks (this text has none) */
    if(capacity>0 && AW_DialHeardSaid(entry,out,capacity)){
        for(i=0;out[i];i++)if(out[i]!=AW_DIAL_LINK_OPEN && out[i]!=AW_DIAL_LINK_CLOSE)out[k++]=out[i];
        out[k]=0;
        return 1;
    }
    if(!AW_DialWindowEntryText(entry,said,sizeof(said)))return 0;
    AW_ExpandDialogue(out,capacity,said);
    return 1;
}
static int journal_read(void *user,long offset,void *out,long bytes){   /* aw_dial_read_t over read_journal */
    char buf[AW_DIAL_ENTRY_ROW+AW_DIAL_LINK_ROW+2];
    (void)user;
    if(bytes<=0 || bytes>(long)sizeof(buf)-1 || !read_journal(offset,buf,(int)bytes+1))return 0;
    memcpy(out,buf,(size_t)bytes);
    return 1;
}
/* The entry's text as the journal holds it before its %-values are filled: AW_DIAL_LINK_OPEN/CLOSE around each of its
 * builder-made spans, the text's own link markers dropped, into PLAIN (CAPACITY); the spans' topics into TOPICS in the
 * same order. The number of links, -1 when the entry cannot be read. Read from disk; nothing kept. */
static int journal_entry_plain(int entry,char *plain,int capacity,unsigned short *topics,int max){
    unsigned char entry_row[AW_DIAL_ENTRY_ROW+1];char raw[1024],marked[1100];aw_dial_span_t spans[PARA_SPANS];
    long text;int n,i,k=0;
    plain[0]=0;
    if(!load() || entry<0 || entry>=table.entries || !read_journal(table.at_entries+(long)AW_DIAL_ENTRY_ROW*entry,(char *)entry_row,sizeof(entry_row)))return -1;
    text=((long)entry_row[0]<<24)|((long)entry_row[1]<<16)|((long)entry_row[2]<<8)|entry_row[3];
    if(text==(long)AW_DIAL_NONE32 || !read_journal(table.at_texts+text,raw,sizeof(raw)))return -1;
    n=AW_DialEntrySpans(&table,entry_row,journal_read,NULL,spans,PARA_SPANS);
    AW_DialMarkSpans(raw,spans,n,marked,sizeof(marked));
    for(i=0;marked[i] && k<capacity-1;i++)if(marked[i]!=0x40 && marked[i]!=0x23)plain[k++]=marked[i];
    plain[k]=0;
    for(i=0;i<n && i<max;i++)topics[i]=spans[i].topic;
    return n<max?n:max;
}
/* The journal's links (OpenMW JournalWindow: the topic names in a page are links to their topic pages): the entry with
 * AW_DIAL_LINK_OPEN/CLOSE around each of its builder-made spans, its %-values filled, the spans' topics into TOPICS in
 * the same order. The number of links, -1 when the entry cannot be read. JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67: the
 * text as it was said when the entry kept it (keep_said), else filled with the values of now (aw_dial.c
 * AW_DialHeardText). */
static int journal_entry_marked(int entry,char *out,int capacity,unsigned short *topics,int max){
    char plain[1100];int n;
    out[0]=0;
    if((n=journal_entry_plain(entry,plain,(int)sizeof(plain),topics,max))<0)return -1;
    AW_DialHeardText(entry,plain,out,capacity,AW_ExpandDialogue);
    return n;
}
/* JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67 (OpenMW journalentry.cpp Entry: the text is filled with the speaker's context
 * when the entry is made, and that text is what its page shows and the save keeps): a new topic page entry whose text
 * has a define keeps it filled now, with this speaker's values and this conversation's ranks, as the window fills it
 * (show_answer); a page then reads it so after a rank, name, race or cell has changed. Called while the talk is open,
 * before the answer's result runs (OpenMW executeTopic: addTopic before executeScript). */
static char said_text[3][1100];   /* keep_said's and journal_entry_how's texts (never both at once): off the stack */
static void keep_said(int entry){
    char *plain=said_text[0],*ranked=said_text[1],*filled=said_text[2];unsigned short topics[PARA_SPANS];int got;
    if(journal_entry_plain(entry,plain,(int)sizeof(said_text[0]),topics,PARA_SPANS)<0 || !AW_DialHasDefine(plain))return;
    if(!fill_line(plain,filled,(int)sizeof(said_text[2]))){   /* aw_text_lut 0: the previous chain, as show_answer */
        rank_defines(plain,ranked,(int)sizeof(said_text[1]));
        AW_GlutFill(speaker,row,ranked,filled,(int)sizeof(said_text[2]));
    }
    got=AW_DialHeardKeep(entry,plain,filled);
    if(got==2)Con_DPrintf("Journal: the topic pages' entries as said are full (64 KB); the oldest copies gave way\n");
    else if(got<0)Con_DPrintf("Journal: a topic page entry could not be kept as said; it reads with the values of now\n");
}
/* dbg journal topic NAME (aw_worldui.c): how a heard entry reads on its page, as said (and whether the values of now
 * would read otherwise) or with the values of now */
static const char *journal_entry_how(int entry){
    char *plain=said_text[0],*kept=said_text[1],*now=said_text[2];unsigned short topics[PARA_SPANS];
    if(!AW_DialHeardSaid(entry,kept,(int)sizeof(said_text[1])))return "with the values of now";
    if(journal_entry_plain(entry,plain,(int)sizeof(said_text[0]),topics,PARA_SPANS)<0)return "as said";
    AW_ExpandDialogue(now,(int)sizeof(said_text[2]),plain);
    return strcmp(now,kept)?"as said, unlike the values of now":"as said, as the values of now read";
}
/* "Your journal has been updated." (OpenMW Journal::addEntry: messageBox #{sJournalEntry}, no sound of its own): the
 * game's own GMST from the table's words, shown as a timed notice; 1 read, nothing kept */
/* DBG-AUTODIALOGUE-73, the journal chain (aw_events.h): dbg events binds it while its journal kind is on; NULL: off */
void (*aw_event_journal_notice)(const char *text,int shown);
static void journal_updated(void){
    char words[AW_DIAL_UI_TEXT+1];
    if(!load() || !read_journal(table.at_ui_texts+(long)AW_DIAL_UI_TEXT*AW_DIAL_TEXT_JOURNAL_ENTRY,words,sizeof(words)))return;
    words[AW_DIAL_UI_TEXT-1]=0;
    if(!words[0])return;
    if(aw_event_box)AW_MsgBoxRaisedBy("the engine's journal update");   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 */
    AW_MsgBoxShow(words,NULL,0);
    if(aw_event_journal_notice)aw_event_journal_notice(words,AW_UISubtitleIs(words));   /* the line on screen now? */
}
/* aw_topic_colours [0|1]: the topic colours off or on, no argument shows the setting (TOPIC-COLOURS-62) */
static void topic_colours_command(void){
    if(Cmd_Argc()>1)Cvar_SetValue(topic_colours.name,atoi(Cmd_Argv(1))?1:0);
    Con_Printf("Topic colours (specific, exhausted): %s\n",AW_DialTopicColours()?"on":"off");
    if(active)refresh();
}
/* AUTODIAL-NO-SERVICE-ROW-STEP-76 (aw_autodial.h): the list row lit under the pointer now, found as draw finds it
 * (hover_find): its index in the list and its label into NAME; -1 none. The "Dial hover: list row" line below and dbg
 * autodialogue's row step read the same answer. */
int AW_DialHoverRow(char *name,int capacity){
    int lr;
    if(name && capacity>0)name[0]=0;
    hover_find();
    if(hover_kind!=HOVER_LIST)return -1;
    lr=box.shown?box.shown[hover_index]:hover_index;
    if(name && capacity>0)Q_snprintf(name,capacity,"%s",label(NULL,lr));
    return lr;
}
/* DIALOGUE-HOVER-COLOURS-MISSING-73: what lights up under the pointer, found as draw finds it, for a scripted check */
static void hover_report(void){
    static const char *kind[]={"none","link","choice","list"};
    char name[64];int lr=AW_DialHoverRow(name,sizeof(name));
    if(lr>=0)Con_Printf("Dial hover: list row %d %s (%s)\n",lr,name,hover_pressed?"pressed":"over");
    else if(hover_kind==HOVER_LINK)
        Con_Printf("Dial hover: link topic %d (%s)\n",hits[hover_index].topic,hover_pressed?"pressed":"over");
    else if(hover_kind==HOVER_CHOICE)Con_Printf("Dial hover: choice %d (%s)\n",hover_index,hover_pressed?"pressed":"over");
    else if(hover_kind==HOVER_GOODBYE)Con_Printf("Dial hover: goodbye (%s)\n",hover_pressed?"pressed":"over");
    else Con_Printf("Dial hover: %s\n",kind[0]);
}
/* DIALOGUE-HOVER-COLOURS-MISSING-73: the colours the gold topic rows reach the screen in: each state's ink and the
 * colour it has in the palette the screen is shown through now (aw_ui.c AW_UIMenuPalette; the game palette when none,
 * before the gamma), beside the gold it should be, so a scripted check compares the drawn colour, not the asked one */
static void inks_report(void){
    static const char *ink_state[AW_DIAL_INKS]={"unlit","over","pressed"};
    byte *p=AW_UIMenuPalette();int k,e;
    if(!p)p=host_basepal;
    if(!p)return;
    for(k=0;k<AW_DIAL_INKS;k++){
        e=AW_UIInk(k);
        Con_Printf("Dial ink %s: entry %d shows %d %d %d, gold %d %d %d\n",ink_state[k],e,p[e*3],p[e*3+1],p[e*3+2],
                   (int)(dial_golds[k]>>16&255),(int)(dial_golds[k]>>8&255),(int)(dial_golds[k]&255));
    }
}
/* DBG-AUTODIALOGUE-73, the first slice: the window reports what it draws for a click: the generation, then each visible
 * topic row with its screen rectangle (x y w h) and its label, then what lights up under the pointer, so a scripted
 * click aims at the drawn row */
static void rows_command(void){
    int i,idx,listrow,n=list_rows();
    if(!active){Con_Printf("Dial rows: no conversation open\n");return;}
    if(ew_on()){   /* ENCHANT-WINDOW-73: the Enchanting window's screen and its targets (the rectangles its clicks test) */
        aw_ew_target_t *t=(aw_ew_target_t *)AW_TryMalloc(sizeof(aw_ew_target_t)*48);
        int count=t?AW_EnchWinTargets(ew,t,48):0;
        Con_Printf("Dial window: %s, %d targets\n",AW_EnchWinName(ew),count);
        for(i=0;i<count;i++)
            Con_Printf("Dial target %s: %d %d %d %d%s%s%s%s%s \"%s\"\n",t[i].id,t[i].rect[0],t[i].rect[1],t[i].rect[2],
                       t[i].rect[3],t[i].on?"":" off",t[i].hover?" hover":"",t[i].sel?" sel":"",t[i].key[0]?" key ":"",
                       t[i].key,t[i].label);
        free(t);return;
    }
    if(bw_on()){   /* BARTER-UI-ICONS-62: the Barter window's targets (the rectangles its clicks test) */
        aw_bw_target_t *t=(aw_bw_target_t *)AW_TryMalloc(sizeof(aw_bw_target_t)*48);
        int count=t?AW_BarterWinTargets(bwin,t,48):0;
        Con_Printf("Dial window: barter, %d targets\n",count);
        for(i=0;i<count;i++)
            Con_Printf("Dial target %s: %d %d %d %d%s%s%s%s%s \"%s\"\n",t[i].id,t[i].rect[0],t[i].rect[1],t[i].rect[2],
                       t[i].rect[3],t[i].on?"":" off",t[i].hover?" hover":"",t[i].sel?" sel":"",t[i].key[0]?" key ":"",
                       t[i].key,t[i].label);
        free(t);return;
    }
    Con_Printf("Dial rows: generation %lu, %d shown, top %d, selection %d\n",layout_gen,box.shown_count,box.top,AW_ListBoxSelected(&box));
    for(i=0;i<n;i++){
        idx=box.top+i;if(idx>=box.shown_count)break;
        listrow=box.shown?box.shown[idx]:idx;
        Con_Printf("Dial row %d: %d %d %d %d %s%s\n",listrow,list_x(),list_y()-1+i*row_h(),LIST_W,row_h(),label(NULL,listrow),
                   row_state(listrow));
    }
    hover_report();
    inks_report();
}
/* DBG-AUTODIALOGUE-73, the first slice: the pointer moved and a button pressed by a command through the SAME entry
 * points the Intuition handler calls (sys_amiga.c: IDCMP_MOUSEMOVE -> IN_AWMouseEvent, IECODE_LBUTTON ->
 * Key_Event(K_MOUSE1), IECODE_RBUTTON -> Key_Event(K_MOUSE3)), so a world window's own pointer, hit-test and click run exactly as for a real mouse (every world
 * window, not only this one; kept here, outside the files the host mouse tests link and the world build's keys). Each
 * step prints a "Pointer" line (the event trace of a run's receipt). */
void IN_AWMouseEvent(int dx,int dy);
void AW_InventoryHoverReport(void);   /* aw_worldui.c, DBG-WINDOW-TARGETS-73: the inventory row under the pointer */
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the travel box (aw_scene.c) and the menus' pointer it has (aw_menu.c) */
int AW_TravelBoxUp(void);
void AW_TravelHoverReport(void);
int AW_MenuPointer(int *x,int *y);
static void pointer_report(void){
    int x=-1,y=-1;
    /* DBG-SCREEN-REPORT-73: a message box takes the pointer first (in_amiga.c IN_AWMouseEvent): its own pointer */
    if(AW_MsgBoxActive()){
        AW_MsgBoxPointer(&x,&y);Con_Printf("Pointer at %d %d (window messagebox, key_dest %d)\n",x,y,(int)key_dest);return;
    }
    /* DBG-SCREEN-NO-DEATH-BOX-74: the death box takes it next (in_amiga.c: aw_death_mouse after the message box's) */
    if(AW_DeathBoxShown()){
        AW_DeathBoxPointer(&x,&y);Con_Printf("Pointer at %d %d (window death, key_dest %d)\n",x,y,(int)key_dest);return;
    }
    /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: the travel box has the menus' pointer (in_amiga.c: key_menu without a world
     * window): where it is and the row under it */
    if(!AW_WorldUIActive() && AW_TravelBoxUp()){
        AW_MenuPointer(&x,&y);Con_Printf("Pointer at %d %d (window travel, key_dest %d)\n",x,y,(int)key_dest);
        AW_TravelHoverReport();return;
    }
    if(AW_WorldUIActive())AW_WorldUIPointer(&x,&y);
    Con_Printf("Pointer at %d %d (window %s, key_dest %d)\n",x,y,AW_WorldUIActive()?"open":"none",(int)key_dest);
    if(active)hover_report();
    else if(AW_InventoryActive())AW_InventoryHoverReport();
}
/* DBG-MENUSPEED-75: with dbg menudelay set, a move glides to its target over the delay and a press rests the delay on
 * it first (aw_menudelay.c, through the same entry points); each step's line comes when it has been given */
static void pointer_done(int tag){
    switch(tag){
    case AW_SI_POINTER_MOVE:Con_Printf("Pointer glide done\n");pointer_report();break;
    case AW_SI_POINTER_PRESS:Con_Printf("Pointer injected press\n");break;
    case AW_SI_POINTER_RELEASE:Con_Printf("Pointer injected release\n");break;
    case AW_SI_POINTER_RPRESS:Con_Printf("Pointer injected right press\n");break;
    case AW_SI_POINTER_RRELEASE:Con_Printf("Pointer injected right release\n");break;
    default:break;
    }
}
static void pointer_move(int dx,int dy){
    Con_Printf("Pointer injected move %d %d\n",dx,dy);
    if(AW_ScriptMove(dx,dy,AW_SI_POINTER_MOVE)>0)pointer_report();
    else if(AW_ScriptBusy())Con_Printf("Pointer move queued: a glide over %d ms (dbg menudelay)\n",AW_MenuDelayMs());
}
static void pointer_button(int key,int down,int tag){
    if(AW_ScriptNow()){pointer_done(tag);Key_Event(key,down?true:false);return;}   /* today's order: the line first */
    if(!AW_ScriptButton(key,down,tag))Con_Printf("Pointer %s queued (dbg menudelay %d ms)\n",down?"press":"release",AW_MenuDelayMs());
}
static void pointer_command(void){
    char *w=Cmd_Argc()>1?Cmd_Argv(1):"";
    int x,y,dx,dy;
    if(!Q_strcasecmp(w,"move") && Cmd_Argc()>3){
        dx=Q_atoi(Cmd_Argv(2));dy=Q_atoi(Cmd_Argv(3));
        pointer_move(dx,dy);return;
    }
    if(!Q_strcasecmp(w,"to") && Cmd_Argc()>3){   /* the delta from where the window's pointer is now */
        /* a glide still under way: where the pointer will be is not known yet */
        if(AW_ScriptBusy()){Con_Printf("Pointer: FAILED: scripted input still waits (dbg menudelay); wait for its line\n");return;}
        /* DBG-SCREEN-REPORT-73: over a message box (over play or a window), from the box's own pointer */
        if(AW_MsgBoxActive())AW_MsgBoxPointer(&x,&y);
        else if(AW_DeathBoxShown())AW_DeathBoxPointer(&x,&y);   /* the death box's own (DBG-SCREEN-NO-DEATH-BOX-74) */
        else if(!AW_WorldUIActive() && AW_TravelBoxUp())AW_MenuPointer(&x,&y);   /* the travel box's (the menus') */
        else if(!AW_WorldUIActive()){Con_Printf("Pointer: no window open\n");return;}
        else AW_WorldUIPointer(&x,&y);
        dx=Q_atoi(Cmd_Argv(2))-x;dy=Q_atoi(Cmd_Argv(3))-y;
        pointer_move(dx,dy);return;
    }
    if(!Q_strcasecmp(w,"down")){pointer_button(K_MOUSE1,1,AW_SI_POINTER_PRESS);return;}
    if(!Q_strcasecmp(w,"up")){pointer_button(K_MOUSE1,0,AW_SI_POINTER_RELEASE);return;}
    /* DBG-POINTER-RIGHT-BUTTON-73: the right button, as sys_amiga.c gives it (IECODE_RBUTTON -> K_MOUSE3): the
     * inventory's item menu, the map's marker */
    if(!Q_strcasecmp(w,"rdown")){pointer_button(K_MOUSE3,1,AW_SI_POINTER_RPRESS);return;}
    if(!Q_strcasecmp(w,"rup")){pointer_button(K_MOUSE3,0,AW_SI_POINTER_RRELEASE);return;}
    if(!Q_strcasecmp(w,"where")){pointer_report();return;}
    Con_Printf("aw_pointer move DX DY | to X Y | down | up | rdown | rup | where\n");
}
/* DBG-BARTER-BUY-BY-SCRIPT-75 (aw_barter.h; docs/FS-UAE-DEVELOPMENT.md "Buying by script"): dbg barter, the window as
 * its rules (aw_barter_rules.c) see it. Everything here only reads: the page (mode), the list's rows and selection, the
 * wares with the price Enter offers on each, the purses. The one way in is the window's keys, pressed through Key_Event
 * as the keyboard gives them (keys.c to aw_worldui.c AW_WorldUIKey to key() above), so the Barter row asks the
 * speaker's Service Refusal (ask, service_refused) and a ware is bought by trade() alone, at the page's price, with its
 * gold check, its haggle, the merchant's gold and the disposition; a thing of the player's is sold the same way on the
 * Sell page (DBG-BARTER-SELL-BY-SCRIPT-75: the merchant's gold, the stolen goods taken back, the haggle, the sound).
 * Nothing a frame, nothing allocated: the command's state is on its stack while it runs. */
extern int con_asked_reply;   /* console.c: a reply a script asked for prints with the debug text off too */
static int bw_page(void *ctx){
    (void)ctx;
    if(!active || !AW_WorldUIActive())return AW_BARTER_PAGE_NONE;
    if(!speaker || ew_on())return AW_BARTER_PAGE_OTHER;   /* self-enchanting, the Enchanting window */
    /* BARTER-UI-ICONS-62: the Barter window: the grid the keys are in */
    if(bw_on())return bwin->side==AW_BW_MERCHANT?AW_BARTER_PAGE_BUY:AW_BARTER_PAGE_SELL;
    return mode==0?AW_BARTER_PAGE_TOPICS:AW_BARTER_PAGE_OTHER;
}
static const char *bw_blocked(void *ctx){
    (void)ctx;
    if(choice_count)return "a Choice is open in the conversation (answer it first: dbg autodialogue guided choice:N)";
    if(goodbye_only)return "the conversation has ended: only its Goodbye is left";
    if(fight_started || travel_after || leave_after || share_after)return "the conversation is closing";
    if(AW_MsgBoxActive())return "a message box is over the conversation (it takes the keys first)";
    if(AW_WorldUICountBoxOpen())return "a count box is open over the Barter window (answer it first: Enter or Esc)";
    if(key_dest!=key_menu)return "the console or another window is over the conversation (it takes no key)";
    return NULL;
}
/* the rows: the topic list's while the topics show, the cells of the grid the keys are in while the window is open (a
 * row is its place among the grid's things, as the window sorts and filters them) */
static int bw_rows(void *ctx){(void)ctx;return bw_on()?bwin->shown_count[bwin->side]:listed;}
static int bw_row(void *ctx,int r,int *ware){
    (void)ctx;
    if(bw_on()){
        if(r<0 || r>=bwin->shown_count[bwin->side])return AW_BARTER_ROW_OTHER;
        if(ware)*ware=r;
        return AW_BARTER_ROW_WARE;
    }
    if(r<0 || r>=listed)return AW_BARTER_ROW_OTHER;
    if(list[r]==CODE_SERVICE(SERVICE_BARTER))return AW_BARTER_ROW_SERVICE;
    return AW_BARTER_ROW_OTHER;
}
static int bw_place(void *ctx,int r){   /* the row's place among the rows shown (the topic list's search kept) */
    int i;
    (void)ctx;
    if(bw_on())return r>=0 && r<bwin->shown_count[bwin->side]?r:-1;
    if(r<0 || !box.shown)return -1;
    for(i=0;i<box.shown_count;i++)if(box.shown[i]==r)return i;
    return -1;
}
static int bw_selected(void *ctx){(void)ctx;return bw_on()?bwin->sel[bwin->side]:AW_ListBoxSelected(&box);}
static int bw_columns(void *ctx){(void)ctx;return bw_on()?AW_BW_COLUMNS:1;}
static int bw_text_keys(void *ctx){(void)ctx;return !bw_on() && pane==PANE_TEXT;}
static int bw_tab(void *ctx){(void)ctx;return bw_on()?bwin->tab:-1;}
static int bw_count_box(void *ctx){(void)ctx;return AW_WorldUICountBoxOpen();}
/* thing K (its place in the grid the keys are in): the merchant's price for one, how many are in the offer */
static int bw_ware(void *ctx,int k,aw_barter_ware_t *w){
    const aw_bw_item_t *it;int s;
    (void)ctx;
    if(!bw_on() || k<0 || k>=bwin->shown_count[s=bwin->side])return 0;
    it=&bitem[s][bwin->shown[s][k]];
    memset(w,0,sizeof(*w));
    Q_snprintf(w->id,sizeof(w->id),"%s",it->id);Q_snprintf(w->name,sizeof(w->name),"%s",it->name);
    w->count=it->count;w->asked=it->price;w->in_offer=it->offered;w->worn=it->worn;
    /* BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: a cell the window refuses when chosen, and why */
    w->refused=it->refused==AW_BW_REFUSE_SUMMONED?AW_BARTER_OUT_SUMMONED:it->refused?AW_BARTER_OUT_NOT_BOUGHT:0;
    return 1;
}
static int bw_in_offer(void *ctx){
    int s,k,n=0;
    (void)ctx;
    if(!bw_on())return 0;
    for(s=0;s<AW_BW_SIDES;s++)for(k=0;k<bview->count[s];k++)n+=bitem[s][k].offered;
    return n;
}
static long bw_balance(void *ctx){(void)ctx;return bw_on()?(long)bview->balance:0L;}
static long bw_gold(void *ctx){(void)ctx;return (long)AW_MwscriptPlayerGold(0);}
static long bw_carried(void *ctx,const char *id){(void)ctx;return (long)AW_StateGet(&aw_state,AW_ITEM,id);}
static long bw_merchant_gold(void *ctx){(void)ctx;return (long)AW_MwscriptMerchantGold(speaker_record,speaker_reference);}
static unsigned long bw_served(void *ctx,int *refused,long *entry){(void)ctx;return AW_DialServed(NULL,0,refused,entry);}
static const char *bw_speaker(void *ctx,unsigned long *reference){
    (void)ctx;
    *reference=speaker_reference;
    return speaker?pr_strings+speaker->v.netname:"";
}
static void bw_press(void *ctx,int which){
    /* AW_BARTER_KEY_HOME ... AW_BARTER_KEY_MAX, then the digits */
    static const int codes[]={0,K_HOME,K_DOWNARROW,K_ENTER,K_TAB,K_RIGHTARROW,K_LEFTARROW,K_END,K_ESCAPE,'o','m'};
    int code;
    (void)ctx;
    if(which>=AW_BARTER_KEY_DIGIT && which<=AW_BARTER_KEY_LAST)code='0'+(which-AW_BARTER_KEY_DIGIT);
    else if(which>=AW_BARTER_KEY_HOME && which<=AW_BARTER_KEY_MAX)code=codes[which];
    else return;
    Key_Event(code,true);Key_Event(code,false);
}
static void bw_say(void *ctx,const char *line){(void)ctx;con_asked_reply++;Con_Printf("%s",line);con_asked_reply--;}
/* DBG-BARTER-SELL-BY-SCRIPT-75: why the player's grid (bw_fill, the player's side) leaves ITEM of the player's things
 * out: not carried, else the grid's own reason (the werewolf robe, a full grid: another reason). A worn copy is no
 * reason since BARTER-SELL-PAGE-HIDES-WORN-KIND-75, and neither is a summoned thing, gold or a kind the merchant does not
 * buy since BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: the grid lists them and refuses them when chosen (the ware's
 * refused, said from the press). Only reads the player's items (aw_state). */
static int bw_left_out(void *ctx,const char *item,aw_barter_ware_t *w){
    int i,pass,found=-1;aw_inventory_item_t it;const char *id;
    (void)ctx;
    for(pass=0;pass<2 && found<0;pass++)   /* the id without case first, then the name */
        for(i=0;i<AW_ItemCount(&aw_state) && found<0;i++){
            if(AW_ITEM_ROW(&aw_state,i)->value<=0)continue;
            id=AW_ITEM_ID(&aw_state,i);
            if(pass==0?!Q_strcasecmp((char *)id,(char *)item):
               AW_InventoryRead(id,&it) && it.name[0] && !Q_strcasecmp(it.name,(char *)item))found=i;
        }
    if(found<0)return AW_BARTER_OUT_NOT_CARRIED;
    id=AW_ITEM_ID(&aw_state,found);
    memset(&it,0,sizeof(it));
    (void)AW_InventoryRead(id,&it);
    Q_snprintf(w->id,sizeof(w->id),"%s",id);Q_snprintf(w->name,sizeof(w->name),"%s",it.name[0]?it.name:id);
    w->count=AW_ITEM_ROW(&aw_state,found)->value;
    return AW_BARTER_OUT_OTHER;
}
/* the thing ID offered is stolen from the speaker or its faction: the window's own Offer then takes it back */
static int bw_stolen(void *ctx,const char *id){(void)ctx;return AW_MwscriptStolenFrom(speaker_record,speaker_reference,id)!=0;}
/* BARTER-UI-ICONS-62: the conversation's derived disposition (the window's bar, the prices' and the haggle's) */
static int bw_disposition(void *ctx){(void)ctx;return active && person?disposition:-1;}
static void barter_command(void){
    aw_barter_args_t a;aw_barter_window_t w;char *argv[5],why[160];int argc=0,i;
    if(Cmd_Argc()-1>5){
        bw_say(NULL,"barter: REFUSED: at most five words: buy ITEM [COUNT] [offer N], sell ITEM [COUNT] [offer N | max], "
                    "status or close\n");return;}
    for(i=1;i<Cmd_Argc();i++)argv[argc++]=Cmd_Argv(i);
    if(!AW_BarterArgs(argc,argv,&a,why,(int)sizeof(why))){
        char line[200];Q_snprintf(line,sizeof(line),"barter: REFUSED: %s\n",why);bw_say(NULL,line);return;}
    if(!sv.active){bw_say(NULL,"barter: REFUSED: start or load a game first\n");return;}
    memset(&w,0,sizeof(w));
    w.page=bw_page;w.blocked=bw_blocked;w.rows=bw_rows;w.row=bw_row;w.place=bw_place;w.selected=bw_selected;
    w.columns=bw_columns;w.text_keys=bw_text_keys;w.tab=bw_tab;w.count_box=bw_count_box;w.ware=bw_ware;
    w.in_offer=bw_in_offer;w.balance=bw_balance;w.gold=bw_gold;w.carried=bw_carried;w.merchant_gold=bw_merchant_gold;
    w.served=bw_served;w.speaker=bw_speaker;w.press=bw_press;w.say=bw_say;w.left_out=bw_left_out;w.stolen=bw_stolen;
    w.disposition=bw_disposition;
    if(a.what==AW_BARTER_STATUS)AW_BarterStatus(&w);
    else if(a.what==AW_BARTER_CLOSE)(void)AW_BarterClose(&w);
    else if(a.what==AW_BARTER_SELL)(void)AW_BarterSell(&w,a.item,a.count,a.offer,a.max);   /* DBG-BARTER-SELL-BY-SCRIPT-75 */
    else (void)AW_BarterBuy(&w,a.item,a.count,a.offer);
}
void AW_DialWindowInit(void){
    Cmd_AddCommand("aw_dial_rows",rows_command);Cmd_AddCommand("aw_pointer",pointer_command);   /* the journal book's topic pages read through these (aw_worldui.c) */
    Cmd_AddCommand("aw_barter",barter_command);   /* dbg barter (DBG-BARTER-BUY-BY-SCRIPT-75) */
    {int t;for(t=AW_SI_POINTER_MOVE;t<=AW_SI_POINTER_RRELEASE;t++)AW_ScriptOnDone(t,pointer_done);}   /* DBG-MENUSPEED-75 */
    aw_journal_heard_count=AW_DialHeardCount;aw_journal_heard_at=AW_DialHeardAt;
    aw_journal_topic_name=AW_DialWindowTopicName;aw_journal_entry_text=journal_entry_filled;
    aw_journal_entry_marked=journal_entry_marked;aw_journal_updated=journal_updated;
    aw_journal_entry_how=journal_entry_how;        /* JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67: dbg journal topic */
    aw_ui_dialogue_backdrop=AW_DialWindowActive;   /* DIALOGUE-BACKDROP-HUD-60: plain black, no HUD behind the window */
    aw_dialogue_palette=dialogue_palette;          /* DIALOGUE-HOVER-COLOURS-MISSING-73: the golds shown exactly */
    aw_stats_standing=stats_standing;              /* FACTION-STATS-PAGE-64 */
    Cvar_RegisterVariable(&topic_colours);Cmd_AddCommand("aw_topic_colours",topic_colours_command);
}
/* PLAYER-CASTING-59 (aw_cast.c): the game's fEffectCostMult from this table (0 when the build has none), and a
 * made spell's magicka cost by the Spellmaking rule it was bought with (-1 without the table) */
float AW_DialwinEffectCostMult(void){return load()?AW_DialSetting(&table,AW_DIAL_SET_EFFECT_COST_MULT):0;}
int AW_DialwinMadeSpellCost(const aw_spell_effect_t *e,int count){
    aw_dial_effect_t d[AW_MADE_EFFECTS];aw_mgef_t m;char name[32];int i;
    if(!load() || count<0 || count>AW_MADE_EFFECTS)return -1;
    for(i=0;i<count;i++){
        sm_effect_info(e[i].effect,&m,name,sizeof(name));
        d[i].base_cost=m.base_cost;d[i].flags=(int)m.flags;d[i].magnitude_min=e[i].magnitude_min;
        d[i].magnitude_max=e[i].magnitude_max;d[i].duration=e[i].duration;d[i].area=e[i].area;d[i].range=e[i].range;
    }
    return AW_DialSpellmakingCost(&table,d,count);
}
/* PLAYER-CASTING-59 (aw_cast.c): an item the player had enchanted, its cast cost before the caster's Enchant skill (the
 * enchantment's points, as OpenMW Enchanting::getBaseCastCost); -1 without the table */
float AW_DialwinMadeItemCost(const aw_spell_effect_t *e,int count,int constant){
    aw_dial_effect_t d[AW_MADE_EFFECTS];aw_mgef_t m;char name[32];int i;
    if(!load() || count<0 || count>AW_MADE_EFFECTS)return -1;
    for(i=0;i<count;i++){
        sm_effect_info(e[i].effect,&m,name,sizeof(name));
        d[i].base_cost=m.base_cost;d[i].flags=(int)m.flags;d[i].magnitude_min=e[i].magnitude_min;
        d[i].magnitude_max=e[i].magnitude_max;d[i].duration=e[i].duration;d[i].area=e[i].area;d[i].range=e[i].range;
    }
    return (float)(int)AW_DialEnchantPoints(&table,d,count,constant,0);
}
/* DBG-SCREEN-REPORT-73 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md): the conversation in the screen report, read after the
 * frame drew it. The window and the texts in the console's letters as draw() draws them (the disposition, the
 * conversation's lines from history_lines itself, the Find line, the rows, Goodbye; the title and the hint box come from
 * what the frame drew); the targets with the rectangles a click takes: each topic row (rows_command's band, hover_find's
 * test), each run of a link and each line of a Choice (hits[], the array a click reads), Goodbye (on_goodbye) and the two
 * scroll bars (bar_at). Nothing in the game changes. */
/* BARTER-UI-ICONS-62: the Barter window in the screen report: its targets as its click test has them
 * (aw_barterwin.c AW_BarterWinTargets: "tab:weapons", "item" "merchant:<name>" / "player:<name>", "button:offer") */
static void bw_screen(const aw_screen_sink_t *k){
    static const int frame[4]={2,2,316,196};
    aw_bw_target_t *t;int n,i,px=-1,py=-1;char kind[24];const char *name;
    if(k->window(k->report,"barter",bview->title,1,frame)<0)return;
    AW_WorldUIPointer(&px,&py);
    k->pointer(k->report,"barter",px,py,keydown[K_MOUSE1]!=0);
    {   /* the title, the grids' names, the total, the offer and the purses (heap: the report only) */
        aw_bw_text_t *x=(aw_bw_text_t *)AW_TryMalloc(sizeof(aw_bw_text_t)*AW_BW_TEXTS);
        int m=x?AW_BarterWinTexts(bwin,x,AW_BW_TEXTS):0,j;
        for(j=0;j<m;j++)k->text(k->report,"barter",x[j].kind,x[j].rect,x[j].text);
        free(x);
    }
    if(!(t=(aw_bw_target_t *)AW_TryMalloc(sizeof(aw_bw_target_t)*48)))return;
    n=AW_BarterWinTargets(bwin,t,48);
    for(i=0;i<n;i++){
        name=strchr(t[i].id,':');
        Q_snprintf(kind,sizeof(kind),"%.*s",name?(int)(name-t[i].id):(int)strlen(t[i].id),t[i].id);
        k->target(k->report,"barter",t[i].kind,kind,name?name+1:NULL,t[i].rect,t[i].label,t[i].rec[0]?t[i].rec:NULL,
                  t[i].on,t[i].hover,t[i].sel,t[i].key[0]?t[i].key:NULL);
    }
    free(t);
}
void AW_DialScreen(const aw_screen_sink_t *k){
    static const int frame[4]={BOX_X,BOX_Y,BOX_W,BOX_H};
    int i,r[4],rows=list_rows(),right=BOX_X+BOX_W-PAD,px=-1,py=-1,total,first,which;
    char line[64],name[64];const char *who,*g;
    if(!active || !AW_WorldUIActive())return;
    if(bw_on()){bw_screen(k);return;}   /* BARTER-UI-ICONS-62: the Barter window holds the screen */
    who=speaker?pr_strings+speaker->v.netname:"";
    if(k->window(k->report,"dialogue",who,1,frame)<0)return;
    report_sink=k;
    hover_find();
    AW_WorldUIPointer(&px,&py);
    k->pointer(k->report,"dialogue",px,py,keydown[K_MOUSE1]!=0);
    if(person){
        Q_snprintf(line,sizeof(line),"%d/100",disposition);
        report_text("value",list_x()+(LIST_W-(int)strlen(line)*char_w())/2,bar_y(),line,right);
    }
    total=history_lines(0,0);first=total-text_rows()-scroll;   /* draw_history's first line (its scroll is clamped) */
    history_lines(2,first<0?0:first);
    Q_snprintf(line,sizeof(line),"Find: %s_",box.search);
    report_text("label",list_x()+2,body_y(),line,right);
    for(i=0;i<rows && box.top+i<box.shown_count;i++){
        int lr=box.shown?box.shown[box.top+i]:box.top+i,topic;const char *l;
        if(lr<listed && list[lr]==CODE_SEPARATOR)continue;
        l=label(NULL,lr);topic=mode==0 && lr<listed && list[lr]>=0;
        report_text("label",list_x()+2,list_y()+i*row_h(),l,right);
        r[0]=list_x();r[1]=list_y()-1+i*row_h();r[2]=LIST_W;r[3]=row_h();
        k->target(k->report,"dialogue",topic?"topic":mode==0?"service":"row",topic?"topic":mode==0?"service":"row",l,r,l,
                  topic?l:NULL,!greyed(lr),hover_kind==HOVER_LIST && hover_index==box.top+i,
                  box.top+i==box.selection && pane==PANE_LIST,NULL);
    }
    if(!box.shown_count)report_text("label",list_x()+2,list_y(),"(no topics)",right);
    g=T(AW_DIAL_TEXT_GOODBYE,"Goodbye");
    {int glyphs=(int)strlen(g);if(glyphs>LIST_W/char_w())glyphs=LIST_W/char_w();
     report_text("label",list_x()+(LIST_W-glyphs*char_w())/2,button_y(),g,right);}
    r[0]=list_x();r[1]=button_y()-1;r[2]=LIST_W;r[3]=row_h();
    k->target(k->report,"dialogue","button","button","goodbye",r,g,NULL,!choice_count,on_goodbye(px,py),0,"Esc");
    for(i=0;i<nhits;i++){
        const hit_t *h=&hits[i];
        r[0]=h->x;r[1]=h->y-1;r[2]=h->w;r[3]=row_h();
        if(h->para==AW_DIAL_HIT_CHOICE){
            Q_snprintf(line,sizeof(line),"%d",h->span+1);
            k->target(k->report,"dialogue","choice","choice",line,r,h->span>=0 && h->span<CHOICES?choice_text[h->span]:"",
                      NULL,1,hover_kind==HOVER_CHOICE && hover_index==h->span,choice_focus==h->span,NULL);
        }else{
            if(!AW_DialWindowTopicName(h->topic,name,sizeof(name)))name[0]=0;
            k->target(k->report,"dialogue","link","link",name,r,name,name,!goodbye_only && link_on(h->topic),
                      hover_kind==HOVER_LINK && hover_para==h->para && hover_span==h->span,focus==i && pane==PANE_TEXT,NULL);
        }
    }
    for(which=BAR_TEXT;which<=BAR_LIST;which++){
        int visible,pos,len;
        bar_lines(which,&total,&visible,&first);
        r[0]=bar_x(which)-1;r[1]=sbar_y(which);r[2]=AW_DIAL_BAR_W+2;r[3]=bar_h(which);
        k->target(k->report,"dialogue","bar","bar",which==BAR_TEXT?"text":"list",r,"",NULL,
                  AW_DialBar(total,visible,first,bar_h(which)-2*AW_DIAL_BAR_ARROW,&pos,&len),bar_at(px,py)==which,0,NULL);
    }
    report_sink=NULL;
}
/* DBG-AUTODIALOGUE-73 (aw_autodial.h): the asks so far, and the last one's Choice row (0 a topic), its answer's INFO
 * entry (-1 none) and its topic's name */
unsigned long AW_DialAsked(int *choice_row,long *entry,char *topic,int capacity){
    if(choice_row)*choice_row=asked_choice;
    if(entry)*entry=asked_entry;
    if(topic && capacity>0 && (asked_topic<0 || !AW_DialWindowTopicName(asked_topic,topic,capacity)))topic[0]=0;
    return asked_count;
}
/* DBG-TRAVEL-SERVICE-75 (aw_autodial.h): the service rows chosen so far, the last one's label, whether the speaker's
 * Service Refusal kept it shut and that answer's INFO entry (-1 none) */
unsigned long AW_DialServed(char *name,int capacity,int *refused,long *entry){
    if(name && capacity>0)Q_snprintf(name,capacity,"%s",served_name);
    if(refused)*refused=served_no;
    if(entry)*entry=served_entry;
    return served_count;
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_autodial.h): the persuasions made so far and the last one, the disposition the
 * window's bar shows (-1: no conversation, or the speaker is no person) and the player's gold */
unsigned long AW_DialPersuaded(aw_ad_persuasion_t *p,int *disposition_shown,long *gold){
    if(p)*p=persuaded_last;
    if(disposition_shown)*disposition_shown=active && speaker && person?disposition:-1;
    if(gold)*gold=AW_MwscriptPlayerGold(0);
    return persuaded_count;
}
/* AUTODIAL-NO-SERVICE-ROW-STEP-76 (aw_autodial.h): the rows picked so far and the last one; the page shown now */
unsigned long AW_DialPicked(aw_ad_pick_t *p){
    if(p)*p=picked_last;
    return picked_count;
}
int AW_DialPage(void){
    if(!active)return AW_AD_PAGE_OTHER;
    switch(mode){
    case 0:return AW_AD_PAGE_TOPICS;
    case 1:return AW_AD_PAGE_PERSUASION;
    case 2:return AW_AD_PAGE_TRAINING;
    case 3:return AW_AD_PAGE_SPELLS;
    case 6:return AW_AD_PAGE_REPAIR;
    default:return AW_AD_PAGE_OTHER;
    }
}
/* the label the window draws for a persuasion row: the actions, the page's Back and the list's Persuasion entry */
const char *AW_DialPersuasionLabel(int r){
    if(r>=0 && r<AW_PERSUADE_KINDS)return T(AW_DIAL_TEXT_ADMIRE+r,actions[r]);
    if(r==AW_AD_PERSUADE_BACK)return T(AW_DIAL_TEXT_BACK,"Back");
    if(r==AW_AD_PERSUADE_ENTRY)return T(AW_DIAL_TEXT_PERSUASION,"Persuasion");
    return "";
}
/* its change mark for the push: what moves the window's texts or targets (never the pointer or the selection) */
unsigned long AW_DialScreenMark(void){
    unsigned long m=2166136261UL;const char *s;
    if(!active)return 0;
    m=(m^layout_gen)*16777619UL;m=(m^(unsigned long)history_len)*16777619UL;m=(m^(unsigned long)nparas)*16777619UL;
    m=(m^(unsigned long)scroll)*16777619UL;m=(m^(unsigned long)choice_count)*16777619UL;m=(m^(unsigned long)box.top)*16777619UL;
    m=(m^(unsigned long)mode)*16777619UL;m=(m^(unsigned long)disposition)*16777619UL;m=(m^(unsigned long)nhits)*16777619UL;
    m=(m^(unsigned long)(hint_until>realtime))*16777619UL;m=(m^(unsigned long)goodbye_only)*16777619UL;
    for(s=box.search;*s;s++)m=(m^(unsigned char)*s)*16777619UL;
    /* BARTER-UI-ICONS-62: the Barter window's offer, tab, grids' scroll and the things in the offer */
    if(bw_on()){
        m=(m^(unsigned long)bview->balance)*16777619UL;m=(m^(unsigned long)bwin->tab)*16777619UL;
        m=(m^(unsigned long)bwin->top[0])*16777619UL;m=(m^(unsigned long)bwin->top[1])*16777619UL;
        m=(m^(unsigned long)bw_in_offer(NULL))*16777619UL;m=(m^(unsigned long)bview->player_gold)*16777619UL;
        m=(m^(unsigned long)bview->merchant_gold)*16777619UL;
    }
    return m|1UL;
}
